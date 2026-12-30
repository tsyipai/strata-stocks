"""Use archived Philly Fed vintages, never the latest revised history for past months."""
from zipfile import ZipFile,ZIP_DEFLATED
from io import BytesIO
from urllib.request import urlopen
from pathlib import Path
import sys,re
import pandas as pd
from lab.universe import D

ROOT='https://www.philadelphiafed.org/-/media/FRBP/Assets/Surveys-And-Data/real-time-data/data-files/xlsx/'
SERIES={'pcpiMvMd':'cpi','rucQvMd':'unemployment','employMvMd':'payroll','iptMvMd':'production'}

def read(f):
    # Some archived spreadsheets have invalid creation dates in docProps.
    fixed=BytesIO()
    with ZipFile(f) as inp, ZipFile(fixed,'w',compression=ZIP_DEFLATED) as out:
        for name in inp.namelist():
            if name!='docProps/core.xml':out.writestr(name,inp.read(name))
    fixed.seek(0)
    return pd.read_excel(fixed,index_col=0,engine='openpyxl')

def vintage_table(f,key):
    df=read(f)
    records=[]
    for col in df.columns:
        parts=re.search(r'(\d{2})([MQ])(\d+)$',str(col))
        if not parts:continue
        y,kind,period=parts.groups()
        if int(y)>40 or int(y)<8:continue
        months=1 if kind=='M' else 3
        # A vintage can be used only after the entire month/quarter AND one week.
        avail=pd.Timestamp(2000+int(y),months*int(period),1)+pd.offsets.MonthEnd()+pd.Timedelta(days=7)
        v=pd.to_numeric(df[col],errors='coerce').dropna()
        if len(v)<14:continue
        val=v.iloc[-1] if key=='unemployment' else v.iloc[-1]/v.iloc[-13]-1
        records.append({'release':avail,key:float(val),key+'_vintage':str(col),key+'_period':str(v.index[-1])})
    if not records:raise ValueError((key,df.iloc[:2,-5:]))
    return pd.DataFrame(records).sort_values('release')

def snapshots(cache,dates):
    cache.mkdir(exist_ok=True,parents=True)
    d=pd.DataFrame({'date':dates})
    for fname,key in SERIES.items():
        path=cache/(fname+'.xlsx')
        if not path.exists():path.write_bytes(urlopen(ROOT+path.name,timeout=60).read())
        v=vintage_table(path,key)
        d=pd.merge_asof(d,v,left_on='date',right_on='release',direction='backward',allow_exact_matches=False,tolerance=pd.Timedelta(days=180))
        d.rename(columns={'release':key+'_screen'},inplace=True)
    return d

def main(cache):
    dates=pd.to_datetime(pd.read_csv(D/'members.csv',usecols=['date']).date.unique())
    d=snapshots(cache,dates)
    print(d.tail(2).to_string(index=False))
    d.to_csv(D/'vintages.csv',index=False)
if __name__=='__main__':main(Path(sys.argv[1]))
