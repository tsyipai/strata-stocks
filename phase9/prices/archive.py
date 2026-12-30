"""Package public source registers and seal the compact data for offline checks."""
import json
from hashlib import sha256
from shutil import copyfile

import pandas as pd

from .signals import ROOT, HERE
from .bridges import ARCHIVES

ARCHIVE_INPUTS = [
    "lab/data/"+name for name in [
        "quotes.parquet","price_edits.parquet","members.csv","fund_ids.csv","identity.csv.gz",
        "acquisition_prices.csv","acquisitions.csv","exit_terms.csv","quote_sources.csv",
        "valuation/acquisitions.csv","valuation/acquisition_prices.csv","valuation/DISH.csv","valuation/PARA.csv",
    ]
] + [
    "phase2/quality/daily.csv","phase4/quality/daily.csv","phase4/quality/audit_prices.csv",
    "phase4/quality/sources.json","phase4/quality/audit_sources.json","recovery/evidence.csv",
    "phase8/data/daily.csv","phase8/data/reference.csv","phase8/data/spy.csv",
    "lab/results/targets/rolling.parquet","lab/identity.py","lab/target_data.py","lab/price_review.py",
    "lab/realized.py","lab/exit_review.py","lab/walk.py","lab/valuation.py","frequency/market.py",
    "phase2/quality/overlay.py","phase4/quality/overlay.py",
]


def seal():
    source = HERE / "source"
    source.mkdir(exist_ok=True)
    for name in ["lab/data/quote_sources.csv","lab/data/acquisitions.csv","lab/data/exit_terms.csv",
                 "lab/data/valuation/acquisitions.csv","phase4/quality/sources.json",
                 "phase4/quality/audit_sources.json","recovery/evidence.csv"]:
        copyfile(ROOT/name,source/name.replace("/","_"))
    calendar = pd.read_csv(ROOT/"phase8/data/daily.csv", usecols=["date"]).set_index("date").loc["2008":]
    prices = pd.read_csv(ROOT/"phase8/data/spy.csv", index_col="date").SPY
    returns = pd.read_csv(ROOT/"phase8/data/reference.csv",index_col="date").spy
    calendar["spy"] = returns.reindex(calendar.index).fillna(prices.pct_change(fill_method=None))
    calendar.to_csv(source/"calendar.csv")
    retained = [HERE/name for name in ("windows.parquet","features.parquet","bridges.parquet","bridges.csv",
                                         "marks.npz","events.parquet","outcomes.parquet","exceptions.csv")]
    retained += sorted(source.glob("*"))
    info = {"archives":ARCHIVES,
            "upstream":{f:sha256((ROOT/f).read_bytes()).hexdigest() for f in ARCHIVE_INPUTS},
            "retained":{str(f.relative_to(HERE)):sha256(f.read_bytes()).hexdigest() for f in retained}}
    (HERE/"manifest.json").write_text(json.dumps(info, indent=2, sort_keys=True)+"\n")


if __name__=="__main__":
    seal()
