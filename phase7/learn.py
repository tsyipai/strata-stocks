"""Offline US downside forecasts. All indices are signal closes, before execution."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


HORIZONS = {"fast": 10, "slow": 63}
PERIODS = {"2011-25": (2011, 2025), "2020": (2020, 2020), "2022": (2022, 2022)}


def _features(r):
    log_return = np.log1p(r)
    price = (1 + r).cumprod()
    return pd.DataFrame({
        "gain5": price.pct_change(5, fill_method=None),
        "gain63": price.pct_change(63, fill_method=None),
        "vol21": log_return.rolling(21).std(),
        "vol126": log_return.rolling(126).std(),
        "drawdown": price / price.rolling(252).max() - 1,
    })


def _outcomes(r):
    """Compute labels only when the entire corresponding horizon is observable."""
    y = pd.DataFrame(index=r.index)
    for target, horizon in HORIZONS.items():
        # Row i starts with return i+2, the first return after execution at i+1.
        windows = np.lib.stride_tricks.sliding_window_view(1 + r.to_numpy()[2:], horizon)
        hit = np.cumprod(windows, axis=1).min(axis=1) <= 0.92
        if target == "slow":
            hit &= y.fast.to_numpy()[:len(hit)] == 0
        y[target] = np.r_[hit.astype(float), np.full(horizon + 1, np.nan)]
        y["known_" + target] = r.index.to_series().shift(-horizon - 1)
    return y


def _metrics(pred, weekly):
    rows = []
    for period, (first, last) in PERIODS.items():
        dates = weekly.index
        sample = weekly.loc[(dates.year >= first) & (dates.year <= last)]
        for target in HORIZONS:
            y = sample[target].dropna()
            model = pred.loc[y.index, target]
            base = pred.loc[y.index, "base_" + target]
            brier = ((model - y) ** 2).mean()
            base_brier = ((base - y) ** 2).mean()
            rows.append(dict(period=period, target=target, n=len(y), events=int(y.sum()),
                             rate=y.mean(), mean_pred=model.mean(), mean_base=base.mean(),
                             brier=brier, base_brier=base_brier, skill=1 - brier / base_brier))
    return pd.DataFrame(rows)


def fit(r):
    """Return daily 1980–2025 forecasts, annual training records and weekly Brier scores.

    r is the complete US daily simple total-return Series from data/daily.csv.
    Annual models use the preceding 15 calendar years of matured weekly origins.
    """
    dates = r.index
    if (not isinstance(dates, pd.DatetimeIndex) or not dates.is_monotonic_increasing
            or not dates.is_unique or not np.isfinite(r).all() or (r <= -1).any()):
        raise ValueError("Expected ordered, unique sessions and finite returns above -100%")
    r = r.loc[:"2025"]
    x = _features(r)
    weeks = r.index.to_period("W-FRI")
    weekly = _outcomes(r).loc[~weeks.duplicated(keep="last")]
    pred = pd.DataFrame(index=r.loc["1980":].index, columns=[
        "fast", "slow", "base_fast", "base_slow"], dtype=float)
    folds = []
    for year in range(1980, 2026):
        test = pred.index[pred.index.year == year]
        cutoff = pd.Timestamp(year, 1, 1)
        previous = weekly.loc[weekly.index >= pd.Timestamp(year - 15, 1, 1)]
        for target in HORIZONS:
            known = "known_" + target
            train = previous.loc[previous[known] < cutoff]
            y = train[target]
            model = make_pipeline(StandardScaler(), LogisticRegression(
                C=0.05, solver="lbfgs", tol=1e-8, max_iter=500))
            model.fit(x.loc[train.index], y)
            pred.loc[test, target] = model.predict_proba(x.loc[test])[:, 1]
            pred.loc[test, "base_" + target] = y.mean()
            folds.append(dict(year=year, target=target, cutoff=cutoff, first=y.index[0],
                              last=y.index[-1], known=train[known].max(), n=len(y),
                              events=int(y.sum()), rate=y.mean()))
    if not np.isfinite(pred).all().all() or not ((pred > 0) & (pred < 1)).all().all():
        raise ValueError("Incomplete or degenerate forecasts")
    return pred, pd.DataFrame(folds), _metrics(pred, weekly)
