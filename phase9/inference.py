"""Paired circular block inference on fixed Phase 9 daily return paths."""

import numpy as np
import pandas as pd


SEED = 9122026
DRAWS = 10_000
N_POLICIES = 230
MONTHS = pd.period_range("2021-01", "2025-12", freq="M")
BLOCK = 12
CONTROLS = ("SPY", "J", "139S")


def _monthly(daily, columns):
    d = daily.index
    if not isinstance(d, pd.DatetimeIndex) or not d.is_unique or not d.is_monotonic_increasing:
        raise ValueError("Expected a strictly increasing DatetimeIndex")
    periods = d.tz_localize(None).to_period("M")
    if not periods.unique().equals(MONTHS):
        raise ValueError("Expected all 60 months of 2021–25 only")
    if not daily.columns.is_unique or not set(columns).issubset(daily.columns):
        raise ValueError("Missing or duplicate return series")
    returns = daily[columns].astype(float)
    if not np.isfinite(returns.to_numpy()).all() or (returns <= -1).any().any():
        raise ValueError("Log growth requires finite daily returns above −100%")
    return np.log1p(returns).groupby(periods).sum().to_numpy()


def _draws(monthly):
    """Resample the same five circular year-long blocks for every path."""
    n = len(monthly)
    starts = np.random.default_rng(SEED).integers(n, size=(DRAWS, n // BLOCK))
    # A draw's annualized log growth is the mean of its five block sums.
    windows = (np.arange(n)[:, None] + np.arange(BLOCK)) % n
    annual = monthly[windows].sum(axis=1)
    sampled = np.zeros((DRAWS, monthly.shape[1]))
    for start in starts.T:
        sampled += annual[start]
    return sampled / starts.shape[1]


def compare(daily, ids, controls=CONTROLS):
    """Compare 230 policies with each control using 10,000 paired draws.

    Inputs are daily simple returns. Estimates and pointwise 95% percentile
    intervals are annual log growth differences. Adjust one-sided p-values
    separately per control using the centered maximum across all policies.
    The bootstrap conditions on these paths and does not rerun selection.
    """
    ids, controls = list(ids), list(controls)
    if len(ids) != N_POLICIES or len(set(ids)) != N_POLICIES:
        raise ValueError("Expected all 230 unique policy IDs")
    if len(controls) != len(CONTROLS) or set(controls) != set(CONTROLS) or set(ids) & set(controls):
        raise ValueError("Expected distinct SPY, J and 139S controls outside the policy set")
    monthly = _monthly(daily, ids + controls)
    observed = monthly.mean(axis=0) * 12
    sampled = _draws(monthly)
    tables = []
    for j, control in enumerate(controls, start=N_POLICIES):
        advantage = observed[:N_POLICIES] - observed[j]
        paired = sampled[:, :N_POLICIES] - sampled[:, [j]]
        low, high = np.quantile(paired, [0.025, 0.975], axis=0)
        maxima = np.sort((paired - advantage).max(axis=1))
        # Count numerical ties in the upper tail, including exact path matches.
        exceed = DRAWS - np.searchsorted(maxima, advantage - 1e-12, side="left")
        p = (1 + exceed) / (DRAWS + 1)
        tables.append(pd.DataFrame({
            "id": ids, "control": control, "logAdvantage": advantage,
            "low": low, "high": high, "adjustedP": p, "support": (low > 0) & (p < 0.05),
        }))
    return pd.concat(tables, ignore_index=True)
