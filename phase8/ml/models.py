"""Recoveries measured from the close after a US signal. No portfolio inputs."""
from hashlib import sha256

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits


INDUSTRIES = ("NoDur", "Durbl", "Manuf", "Enrgy", "Chems", "BusEq", "Telcm",
              "Utils", "Shops", "Hlth", "Money", "Other")
CALENDAR_SHA256 = "3c4ee6bd137def0bc8cfac4d35a9c8c981f79317253dbd1d66daa79e9b3ec5af"
HORIZON = 42
SEED = 8122026
PERIODS = {"2011-2025": (2011, 2025), "2020": (2020, 2020), "2022": (2022, 2022)}
FEATURES = {
    "basic": ("gain5", "gain21", "gain63", "gain126", "vol21", "vol63", "drawdown252"),
    "rich": ("gain5", "gain21", "gain63", "gain126", "vol21", "vol63", "drawdown252",
             "breadth21", "breadth63", "dispersion63", "leadership63"),
}
METHODS = {
    "logit": ("Logistic regression", "StandardScaler, L2, C=0.05, lbfgs, tol=1e-8, max_iter=500"),
    "rf": ("Random forest", "64 bootstrap trees, depth 4, min leaf 30, sqrt features, seed 8122026"),
    "gb": ("Gradient boosting", "40 trees, depth 2, min leaf 30, learning rate 0.05, seed 8122026"),
    "avg": ("Probability average", "Equal weights on logit, rf and gb with the same features"),
}
SPEC = {f"{family}_{group}": dict(method=method, features=group, settings=settings)
        for group in FEATURES for family, (method, settings) in METHODS.items()}
MODEL_KEYS = tuple(SPEC)


def _aligned(r, industries):
    """Fail closed on session gaps, invalid returns or unexpected industry names."""
    if not isinstance(r, pd.Series) or not isinstance(industries, pd.DataFrame):
        raise ValueError("Expected a Series and DataFrame of daily simple returns")
    if not industries.columns.is_unique or set(industries) != set(INDUSTRIES):
        raise ValueError("Expected all 12 French industry portfolios")
    for data in (r, industries):
        dates = data.index
        if (not isinstance(dates, pd.DatetimeIndex) or dates.tz is not None
                or not dates.is_monotonic_increasing or not dates.is_unique
                or not dates.equals(dates.normalize())):
            raise ValueError("Expected sorted, unique US session dates")
        values = data.to_numpy(dtype=float)
        if not np.isfinite(values).all() or (values <= -1).any() or (values >= 1).any():
            raise ValueError("Invalid simple returns for these US archives")
    r = r.loc["1960":"2025"]
    industries = industries.loc["1960":"2025", list(INDUSTRIES)]
    sessions = "\n".join(r.index.strftime("%Y-%m-%d")).encode()
    if not r.index.equals(industries.index) or sha256(sessions).hexdigest() != CALENDAR_SHA256:
        raise ValueError("Require exact joint US session calendar for 1960–2025")
    return r.astype(float), industries.astype(float)


def _features(r, industries):
    log_returns = np.log1p(r)
    price = (1 + r).cumprod()
    x = pd.DataFrame(index=r.index)
    for n in (5, 21, 63, 126):
        x[f"gain{n}"] = np.expm1(log_returns.rolling(n).sum())
    for n in (21, 63):
        x[f"vol{n}"] = log_returns.rolling(n).std()
    x["drawdown252"] = price / price.rolling(252).max() - 1
    # Shift on the shared US calendar before computing any industry statistic.
    lagged = np.log1p(industries).shift(21)
    for n in (21, 63):
        gains = np.expm1(lagged.rolling(n).sum())
        x[f"breadth{n}"] = gains.gt(0).mean(axis=1).where(gains.notna().all(axis=1))
    x["dispersion63"] = gains.std(axis=1, ddof=1)
    x["leadership63"] = (gains[["Durbl", "Manuf", "BusEq"]].mean(axis=1)
                          - gains[["NoDur", "Hlth", "Utils"]].mean(axis=1))
    return x


def _outcomes(r):
    """The first earned market return is t+2. Even early failures mature at t+43."""
    y = pd.DataFrame(index=r.index)
    y["known"] = r.index.to_series().shift(-(HORIZON + 1))
    y["event"] = np.nan
    if len(r) >= HORIZON + 2:
        windows = np.lib.stride_tricks.sliding_window_view(1 + r.to_numpy()[2:], HORIZON)
        paths = np.cumprod(windows, axis=1)
        y.loc[y.known.notna(), "event"] = (
            (paths[:, -1] > 1) & (paths.min(axis=1) > 0.92)).astype(float)
    return y


def _weekly(r):
    origins = r.index.to_period("W-FRI")
    return _outcomes(r).loc[~origins.duplicated(keep="last")]


def _estimators():
    return {
        "logit": make_pipeline(StandardScaler(), LogisticRegression(
            C=0.05, solver="lbfgs", tol=1e-8, max_iter=500)),
        "rf": RandomForestClassifier(n_estimators=64, max_depth=4, min_samples_leaf=30,
                                     max_features="sqrt", random_state=SEED, n_jobs=1),
        "gb": GradientBoostingClassifier(n_estimators=40, max_depth=2, min_samples_leaf=30,
                                         learning_rate=0.05, random_state=SEED),
    }


def _year(x, weekly, year):
    cutoff = pd.Timestamp(year, 1, 1)
    start = pd.Timestamp(year - 15, 1, 1)
    eligible = weekly.loc[(weekly.index >= start) & (weekly.index < cutoff)]
    train = eligible.loc[eligible.known < cutoff]
    y = train.event
    if (len(y) < 700 or y.isna().any() or y.sum() < 50 or (1 - y).sum() < 50
            or not (train.known > y.index).all()):
        raise ValueError(f"Invalid or insufficient mature weekly observations for {year}")
    test = x.loc[str(year)]
    pred = pd.DataFrame(index=test.index, columns=(*MODEL_KEYS, "base"), dtype=float)
    pred["base"] = y.mean()
    folds = []
    for group, names in FEATURES.items():
        inputs = x.loc[y.index, list(names)].to_numpy()
        today = test.loc[:, list(names)].to_numpy()
        if not np.isfinite(inputs).all() or not np.isfinite(today).all():
            raise ValueError(f"Incomplete features for {year}")
        components = []
        for family, estimator in _estimators().items():
            key = f"{family}_{group}"
            estimator.fit(inputs, y.to_numpy())
            pred[key] = estimator.predict_proba(today)[:, 1]
            components.append(key)
        pred[f"avg_{group}"] = pred[components].mean(axis=1)
        for key in (*components, f"avg_{group}"):
            folds.append(dict(year=year, model=key, **SPEC[key], n_features=len(names),
                              fitted=key in components, cutoff=cutoff, first=y.index[0],
                              last=y.index[-1], known=train.known.max(), n=len(y),
                              purged=len(eligible) - len(y), events=int(y.sum()), rate=y.mean(),
                              test_first=test.index[0], test_last=test.index[-1], n_test=len(test)))
    return pred, folds


def _ece(p, y):
    """Ten fixed width bins. The last includes probability 1."""
    bins = np.minimum((10 * p).astype(int), 9)
    return np.abs(np.bincount(bins, weights=p - y, minlength=10)).sum() / len(y)


def _metrics(pred, weekly):
    scores = []
    for period, (first, last) in PERIODS.items():
        sample = weekly.loc[str(first):str(last)].dropna()
        y = sample.event.to_numpy()
        forecasts = pred.loc[sample.index]
        base = forecasts.base.to_numpy()
        reference = np.mean((base - y) ** 2)
        for model in MODEL_KEYS:
            p = forecasts[model].to_numpy()
            brier = np.mean((p - y) ** 2)
            scores.append(dict(period=period, model=model, **SPEC[model], first=sample.index[0],
                               last=sample.index[-1], known=sample.known.max(), n=len(y),
                               events=int(y.sum()), event_rate=y.mean(), mean_p=p.mean(),
                               mean_base=base.mean(), bias=p.mean() - y.mean(),
                               brier=brier, base_brier=reference, brier_skill=1 - brier / reference,
                               ece10=_ece(p, y), base_ece10=_ece(base, y)))
    return pd.DataFrame(scores)


def fit(r, industries):
    """Return daily US probabilities, annual audit rows and weekly forecast scores."""
    r, industries = _aligned(r, industries)
    x = _features(r, industries)
    weekly = _weekly(r)
    forecasts, folds = [], []
    with threadpool_limits(limits=1):
        for year in range(1980, 2026):
            block, rows = _year(x, weekly, year)
            forecasts.append(block)
            folds.extend(rows)
    pred = pd.concat(forecasts).rename_axis("date")
    if (not pred.index.equals(r.loc["1980":].index)
            or not np.isfinite(pred).all().all() or ((pred < 0) | (pred > 1)).any().any()):
        raise ValueError("Invalid daily probabilities")
    return pred, pd.DataFrame(folds), _metrics(pred, weekly)
