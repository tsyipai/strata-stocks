"""Audit compact data offline. --sources also replays the private raw archives."""
import argparse
import json

import numpy as np
import pandas as pd

from .build import (
    ESTIMATES, EVENTS, HERE, INPUT, KEY, ROOT, SEC,
    align, archive, base, dated_panel, digest, eligible, score, vintages
)


def verify(full=False):
    inventory = json.loads((HERE / "manifest.json").read_text())
    for rel, expected in inventory["sha256"].items():
        path = ROOT / rel
        if not full and (path == ESTIMATES or path.name == "evidence.parquet"):
            continue
        assert digest(path) == expected, path

    m = pd.read_parquet(INPUT, columns=KEY + ["cik", "start_date"])
    m = m[m.date >= "2010-12"].reset_index(drop=True)
    assert not m.duplicated(KEY).any() and len(m) == 88090
    sec = pd.read_parquet(SEC)
    sec = sec[
        sec["items"].str.contains("2.02", regex=False, na=False) & sec.usable]
    event = pd.read_parquet(EVENTS)
    pd.testing.assert_frame_equal(event[KEY], m[KEY])
    plan = eligible()
    a, b = [pd.read_parquet(HERE / f"{name}.parquet") for name in ("panel", "calendar")]
    for panel in (a, b):
        pd.testing.assert_frame_equal(panel[KEY], m[KEY])
        obs = panel.surprise_sign.notna()
        assert panel.drop(columns=KEY).notna().eq(obs, axis=0).all().all()
        assert panel.loc[obs, "surprise_sign"].eq(np.sign(panel.loc[obs, "surprise_scaled"])).all()
        assert panel.loc[obs, "surprise_scaled"].abs().le(1).all()
        assert panel[obs].surprise_accession.eq(event[obs].e_earnings_accession).all()
        x = m[obs].merge(panel[obs], on=KEY, validate="1:1").merge(
            sec, left_on=["surprise_accession", "cik"], right_on=["accession", "cik"],
            validate="m:1")
        assert len(x) == obs.sum() and x.surprise_asof.eq(x.filed).all()
        stamp = x[["filed", "accepted"]].max(axis=1).str[:10]
        delayed = pd.to_datetime(stamp) + pd.Timedelta(days=3)
        ready = pd.to_datetime(x.filed.map(lambda d: plan[d]["ready"]))
        assert pd.to_datetime(x.surprise_available).eq(delayed.where(delayed > ready, ready)).all()
        assert x.start_date.le(x.surprise_asof).all() and x.surprise_available.le(x.date).all()
        assert (pd.to_datetime(x.date) - delayed).dt.days.between(0, 89).all()
        if "estimate_date" in x:
            assert x.start_date.le(x.estimate_date).all()
            assert (pd.to_datetime(x.filed) - pd.to_datetime(x.estimate_date)).dt.days.between(3, 35).all()
    pd.testing.assert_frame_equal(a.dropna()[b.columns], b.loc[a.surprise_sign.notna()])

    if full:
        sources, raw = archive()
        expected, evidence = align(base(), score(raw))
        pd.testing.assert_frame_equal(expected, b)
        prior = vintages(evidence)
        pd.testing.assert_frame_equal(dated_panel(expected, prior), a)
    return dict(keys=len(m), vintage_rows=len(a.dropna()), calendar_rows=len(b.dropna()),
                checked_raw=full)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", action="store_true")
    print(verify(ap.parse_args().sources))
