"""Build only signal-day inputs, requiring complete windows for each statistic."""
from pathlib import Path

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
YEARS = range(2010, 2026)
LAGS = [f"lag{i}" for i in range(252, -1, -1)]


def save(frame, filename):
    frame.to_parquet(HERE / filename, compression='zstd', index=False, use_dictionary=False)


def members():
    raw = pd.read_csv(ROOT / "lab/data/members.csv")
    raw = raw.loc[raw.date.str[5:7].eq("12") & raw.date.between("2009", "2025")]
    raw = raw.assign(year=raw.date.str[:4].astype(int) + 1)
    ids = pd.read_csv(ROOT / "lab/data/identity.csv.gz", usecols=["date", "ticker", "security_id"])
    out = raw.merge(ids, on=["date", "ticker"], how="left", validate="1:1")
    if (out.security_id.isna().any() or out.duplicated(["year", "security_id"]).any()
            or set(out.year) != set(YEARS) or (out.start_date > out.date).any()):
        raise ValueError("Review membership or dated security map")
    return out.sort_values(["year", "ticker"]).reset_index(drop=True)


def extract_signals(px, roster):
    blocks = []
    for year, group in roster.groupby("year"):
        signal, entry = group.date.unique().item(), group.entry.unique().item()
        if list(px.loc[str(year-1):str(year-1)+'-12-31'].index[-2:]) != [signal, entry]:
            raise ValueError(f"Unexpected December signal or entry in {year-1}")
        window = px.loc[:signal, group.ticker].tail(253)
        if window.index[-1] != signal or len(window) != 253:
            raise ValueError("Missing signal dates")
        q = pd.DataFrame(window.to_numpy().T, columns=LAGS, index=group.index)
        meta = group[["date", "ticker", "year"]].assign(first=window.index[0])
        blocks.append(meta.join(q))
    save(pd.concat(blocks), "windows.parquet")


def features():
    windows = pd.read_parquet(HERE / "windows.parquet")
    q = windows[LAGS].to_numpy()
    if np.isinf(q).any() or (q <= 0).any():
        raise ValueError("Non-positive price")
    out = windows[["date", "ticker", "year"]].copy()
    for n in (21, 63, 126, 252):
        window = q[:, -n-1:]
        complete = np.isfinite(window).all(axis=1)
        out[f"gain{n}"] = np.where(complete, window[:, -1] / window[:, 0] - 1, np.nan)
        if n in (63, 126):
            ret = window[:, 1:] / window[:, :-1] - 1
            out[f"vol{n}"] = ret.std(axis=1, ddof=1) * np.sqrt(252)
    out["skip21"] = np.where(complete, q[:, -22] / q[:, 0] - 1, np.nan)
    out["drawdown"] = q[:, -1] / q.max(axis=1) - 1
    return out


if __name__ == "__main__":
    save(features(), "features.parquet")
