"""Optional offline reduction of three archive ZIPs to successor-independent marks."""
import hashlib
import io
from pathlib import Path
from zipfile import ZipFile
import sys

import numpy as np
import pandas as pd

from .signals import save

ANCHORS = {
    "2017-04-25": "DNB",
    "2017-07-25": "BBBY",
    "2018-03-16": "CHK",
    "2018-03-27": "AET ANDV APC CA CELG COL DPS ESRX EVHC FOX FOXA GGP GPS LLL NFX PX RHT SCG STI TSS TWX VIAB XL",
    "2020-04-01": "ADS ALXN CXO ETFC FLIR KSU MXIM MYL NBL RTN VAR XEC XLNX HBI JWN",
}
ARCHIVES = {"tsaustin.zip":"b1c75f35ff89b794e55af7de3a4a3e4d24672ffaea186af2d3c55fb219b46454",
            "sp240.zip":"ab25718a906f545673c52631563e0b1a7597554a8d0e491bef4376278743db6f",
            "sp305.zip":"2ff104bd83ffb636b62969b4deb93d52be69a51543d3f4df6763d54736f820fd"}


def extract(files):
    for file, (name, expected) in zip(files, ARCHIVES.items(), strict=True):
        with Path(file).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise ValueError(f"Check input digest for {name}")
    wanted = {b'"'+s.encode()+b'"' for names in ANCHORS.values() for s in names.split()}
    with ZipFile(files[0]) as archive:
        def collect(kind):
            with archive.open("stocks_latest/" + kind + "_latest.csv") as f:
                data = next(f) + b"".join(line for line in f if line.split(b",", 1)[0] in wanted
                                           and b'"2017' <= line.split(b",", 2)[1] < b'"2021')
            return pd.read_csv(io.BytesIO(data))
        raw = collect("stock_prices")
        div = collect("dividends")
    series = raw.merge(div, on=["symbol","date"], how="left", validate="1:1")
    blocks = []
    for anchor, names in ANCHORS.items():
        year = int(anchor[:4])
        for t in names.split():
            final = "2020-11-13" if t == "MYL" else f"{year}-12-31"
            q = series.loc[(series.symbol==t) & (series.volume>0)
                           & series.date.between(f"{year}-01-01", final)].sort_values("date").copy()
            if (q.split_coefficient!=1).any() or (q.close<=0).any():
                raise ValueError("Inspect split or price " + t)
            q.dividend = q.dividend.fillna(0)
            blocks.append(q[["date","symbol","close","volume","dividend"]].assign(source="tsaustin"))
    for file, keys, key in zip(files[1:], [["NLSN","FBHS"],["ABMD"]], ["sp240","sp305"]):
        with ZipFile(file) as z, z.open("sp500_stocks.csv") as f:
            d = pd.read_csv(f)
        d = d[(d.Date>="2021-12-31") & d.Symbol.isin(keys) & (d.Volume>0)]
        d = d.rename(columns={"Date":"date","Symbol":"symbol","Close":"close","Volume":"volume",
                               "Adj Close":"adjusted"})
        blocks.append(d[["date","symbol","close","volume","adjusted"]].assign(source=key))
    return pd.concat(blocks, ignore_index=True).sort_values(["symbol","date"]).reset_index(drop=True)


if __name__ == "__main__":
    save(extract(sys.argv[1:]), "bridges.parquet")
