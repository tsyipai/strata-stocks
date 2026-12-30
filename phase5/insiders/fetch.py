"""Fetch only original SEC data, with a rate limit. The local cache is optional."""
import io, os, re, time
from pathlib import Path
from urllib.request import Request,urlopen
from zipfile import ZipFile
HERE=Path(__file__).resolve().parent
RAW=HERE/'.cache'
BASE='https://www.sec.gov'
INDEX=BASE+'/data-research/sec-markets-data/insider-transactions-data-sets'
QUARTERS=[f'{y}q{q}' for y in range(2010,2026) for q in range(1,5)]
def file_for(q):return RAW/(q+'.zip')
def get(url):
    user=os.environ.get('SEC_USER_AGENT','Strata investment research public archive reader')
    time.sleep(.37)
    with urlopen(Request(url,headers={'User-Agent':user}),timeout=80) as f:
        return f.read()
def links():
    index=RAW/'index.html'
    if not index.exists():index.write_bytes(get(INDEX))
    ls=re.findall('href="([^"]+/(\\d{4}q[1-4])_form345.zip)"',index.read_text())
    return {q:BASE+url if url.startswith('/') else url for url,q in ls}
def main():
    RAW.mkdir(exist_ok=True)
    urls=links()
    for k in QUARTERS[::-1]:
        if file_for(k).exists():continue
        try:
            payload=get(urls[k])
            with ZipFile(io.BytesIO(payload)) as z:
                assert 'SUBMISSION.tsv' in z.namelist()
            file_for(k).write_bytes(payload)
            print(k,len(payload),flush=True)
        except Exception as e:
            print(k,repr(e),flush=True)
if __name__=='__main__':main()
