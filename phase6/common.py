"""Immutable files for the Phase 6 experiment."""
from hashlib import sha256
import json, tempfile, os
from pathlib import Path
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
OUT=HERE/'results'
SEED=20261229
DRAWS=10000
CRISES={'1987':(1987,1987),'2000–02':(2000,2002),'2007–09':(2007,2009),'2020':(2020,2020),'2022':(2022,2022)}
FAMILIES=['Regime','Warning','Recovery','Calibration','Allocation','Combination']

def require(test,msg):
    if not test: raise ValueError(msg)

def pack(data):
    return (json.dumps(data,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def put(path,data):
    if isinstance(data,pd.DataFrame):
        data=data.to_csv(index=False).encode()
    if not isinstance(data,bytes): data=pack(data)
    path.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        try: os.link(f.name,path)
        except FileExistsError: require(path.read_bytes()==data,'Archive conflict '+str(path))
    finally: Path(f.name).unlink(missing_ok=True)

def read(name):
    return pd.read_csv(HERE/name,parse_dates=['date'],index_col='date')
