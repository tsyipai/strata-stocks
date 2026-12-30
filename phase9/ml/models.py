"""Point-in-time annual stock rankings. Only the supplied panel defines candidates."""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import roc_auc_score
from threadpoolctl import threadpool_limits


PRICE = ["gain21", "gain63", "gain126", "gain252", "skip21", "vol63", "vol126", "drawdown"]
FUND = [
    "f_sales_yoy", "f_sales_accel", "f_earnings_yoy", "f_earnings_accel",
    "f_roa", "f_operating_margin", "f_leverage", "f_cash_assets", "f_asset_growth",
    "f_cashflow_assets", "f_accruals",
    "v_book_float", "v_earnings_float", "v_sales_float", "v_cashflow_float",
]
FEATURES = {"price": PRICE, "fund": FUND, "both": PRICE + FUND}
METHODS = {
    "ridge": "Ridge regression",
    "logit": "Logistic regression",
    "forest": "Random forest",
    "boost": "Gradient boosting",
    "blend": "Average rank",
}
SPEC = {
    f"{group}_{method}": f"{title} · {inputs}"
    for group, inputs in [("price", "prices"), ("fund", "fundamentals"),
                          ("both", "prices and fundamentals")]
    for method, title in METHODS.items()
}
SEED = 9025
ID = ["year", "ticker"]


def _check_dates(panel):
    d = pd.to_datetime(panel["date"], format="%Y-%m-%d")
    if not ((d.dt.year == panel.year - 1) & (d.dt.month == 12)).all():
        raise ValueError("Expected December signals from the year before holding")
    if not d.groupby(panel.year).nunique().eq(1).all():
        raise ValueError("Expected a common signal date for each annual cross-section")
    for field in ("filing_date", "period_end", "float_date"):
        if field in panel:
            known = pd.to_datetime(panel[field], format="%Y-%m-%d")
            if (known > d).any():
                raise ValueError(f"{field} after signal date")
    for field in ("f_filing_age", "v_float_age"):
        if field in panel and (panel[field] < 0).any():
            raise ValueError(f"Negative {field}")


def _ranks(values, years=None):
    """Average tied ranks at the centers of equal-width percentile intervals."""
    data = values if years is None else values.groupby(years)
    sizes = values.count() if years is None else data.transform("count")
    return (data.rank(method="average") - 0.5) / sizes


def _predict(X, X_new, percentile, beat):
    models = {
        "ridge": Ridge(alpha=25.0, solver="cholesky"),
        "logit": LogisticRegression(C=0.1, solver="lbfgs", max_iter=500, tol=1e-8),
        "forest": RandomForestRegressor(
            n_estimators=64, max_depth=5, min_samples_leaf=30, max_features="sqrt",
            bootstrap=True, n_jobs=1, random_state=SEED,
        ),
        "boost": HistGradientBoostingRegressor(
            max_iter=40, learning_rate=0.05, max_depth=3, max_leaf_nodes=8,
            min_samples_leaf=40, l2_regularization=1.0,
            early_stopping=False, random_state=SEED,
        ),
    }
    pred = pd.DataFrame(index=X_new.index)
    for method, model in models.items():
        if method == "logit":
            if beat.nunique() == 1:
                pred[method] = float(beat.iloc[0])
            else:
                pred[method] = model.fit(X, beat).predict_proba(X_new)[:, 1]
        else:
            pred[method] = model.fit(X, percentile).predict(X_new)
    if not np.isfinite(pred.to_numpy()).all():
        raise ValueError("Non-finite model prediction")
    ranks = _ranks(pred)
    ranks["blend"] = ranks.mean(axis=1)
    return ranks


def _diagnostics(scores, labels):
    """Evaluate all available annual forecasts after the model loop is complete."""
    obs = scores.merge(labels, on=ID, how="left", validate="one_to_one")
    rows = []
    for year, frame in obs.groupby("year"):
        sample = frame.dropna(subset=["net", "spy"])
        beat = sample.net.gt(sample.spy)
        for key in SPEC:
            pred = sample[key]
            rho = auc = np.nan
            if pred.nunique() > 1 and sample.net.nunique() > 1:
                rho = pred.corr(sample.net, method="spearman")
            if beat.nunique() == 2:
                auc = roc_auc_score(beat, pred)
            rows.append(dict(year=year, key=key, n=len(sample), spearman=rho, auc=auc))
    return pd.DataFrame(rows)


def fit(panel, outcomes):
    """Return all candidate scores, chronological fold records and forecast metrics.

    panel contains annual snapshots from 2010 through the last holding year.
    outcomes may omit predictions without known outcomes. A short panel ending
    in 2015 or later is supported for historical prefix checks.
    """
    panel = panel.loc[panel.year.between(2010, 2025)].sort_values(ID).reset_index(drop=True)
    if panel[ID].isna().any().any() or panel.duplicated(ID).any():
        raise ValueError("Expected one dated candidate per year and ticker")
    years = sorted(panel.year.unique())
    if not years or years[-1] < 2015 or years != list(range(2010, years[-1] + 1)):
        raise ValueError("Expected consecutive years beginning in 2010 through at least 2015")
    _check_dates(panel)

    # No outcome data, issuer identity or future coverage enter the feature transform.
    raw = panel[PRICE + FUND].astype(float).replace([np.inf, -np.inf], np.nan)
    X = (2 * _ranks(raw, panel.year) - 1).fillna(0.0)
    labels = outcomes[ID + ["net", "spy", "unresolved"]]
    usable = labels.unresolved.eq(False) & np.isfinite(labels.net) & np.isfinite(labels.spy)
    known = labels.loc[usable, ID + ["net", "spy"]]
    pieces, folds = [], []
    with threadpool_limits(limits=1):
        for year in range(2015, years[-1] + 1):
            # Only matured labels can be joined. Keep the original panel index
            # so each training row addresses the same row of transformed inputs.
            mature = panel.loc[panel.year <= year - 2, ID]
            past = known.loc[known.year <= year - 2].set_index(ID)
            train = mature.join(past, on=ID, how="inner", validate="one_to_one")
            if set(train.year) != set(range(2010, year - 1)):
                raise ValueError(f"Missing training year before {year}")
            test = panel[panel.year == year]
            pct = _ranks(train.net, train.year)
            beat = train.net.gt(train.spy)
            frame = test[ID].copy()
            for group, columns in FEATURES.items():
                predicted = _predict(X.loc[train.index, columns], X.loc[test.index, columns], pct, beat)
                frame = frame.join(predicted.add_prefix(group + "_"))
            pieces.append(frame)
            folds.append(dict(
                year=year, date=str(test.date.iloc[0])[:10], train_start=train.year.min(),
                train_end=train.year.max(), label_cutoff=f"{year - 2}-12-31",
                train_n=len(train), excluded_n=len(mature) - len(train),
                train_beats=int(beat.sum()), scored_n=len(test),
                price_all_missing=int(raw.loc[test.index, PRICE].isna().all(axis=1).sum()),
                fund_all_missing=int(raw.loc[test.index, FUND].isna().all(axis=1).sum()),
            ))
    scores = pd.concat(pieces, ignore_index=True)
    return scores, pd.DataFrame(folds), _diagnostics(scores, known)
