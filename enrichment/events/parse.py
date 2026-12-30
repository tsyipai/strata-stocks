"""SEC submissions parser. Original 8-K metadata, without read-through to amended events."""
from datetime import date, datetime, timedelta, timezone
import json, re

# Membership is per item. One accession can flag several distinct categories.
CATEGORIES={
    'earnings':{'2.02'},
    'leadership':{'5.02'},
    'regfd':{'7.01'},
    'agreement':{'1.01','1.02'},
    'transaction':{'2.01'},
    'financing':{'2.03'},
    'risk':{'1.03','1.05','2.04','2.05','2.06','3.01','4.02'},
}
FIELDS=('form','filingDate','acceptanceDateTime','accessionNumber','items','primaryDocument')
def parse_submissions(cik,payload,*,start='2010-01-01',end=None):
    """Parse one recent or historic SEC JSON. 'available' is the research date with two full intervening days."""
    cik=int(cik)
    if not (0<cik<10**10):raise ValueError('Invalid SEC CIK')
    z=payload if isinstance(payload,dict) else json.loads(payload)
    if 'filings' in z:
        if int(z['cik'])!=cik:raise ValueError('CIK mismatch')
        z=z['filings']['recent']
    out=[]
    for form,day,stamp,accession,items,doc in zip(*(z[k] for k in FIELDS),strict=True):
        if form!='8-K' or day<start or (end is not None and day>end):continue
        filed=date.fromisoformat(day)
        accepted=datetime.fromisoformat(stamp)
        if accepted.utcoffset() is None:raise ValueError('Missing timezone')
        visible=max(filed,accepted.astimezone(timezone.utc).date())+timedelta(days=3)
        if not re.fullmatch(r'\d{10}-\d\d-\d{6}',accession):raise ValueError('Invalid accession')
        codes=set(re.split('[,; ]+',items.strip()))-{''}
        if any(not re.fullmatch(r'\d+\.\d\d',s) for s in codes):raise ValueError(f'Bad SEC items {items}')
        out.append(dict(cik=cik,filed=day,accepted=stamp,available=visible.isoformat(),accession=accession,
                        items=','.join(sorted(codes)),document=doc,
                        **{k:bool(v&codes) for k,v in CATEGORIES.items()}))
    return out

def link(cik,accession):
    """EDGAR filing index URL. Never follow arbitrary links from the response."""
    if not re.fullmatch(r'\d{10}-\d\d-\d{6}',accession):raise ValueError('Invalid accession')
    return f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace("-","")}/{accession}-index.htm'
