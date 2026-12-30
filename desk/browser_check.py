"""Exercise online data refresh and offline artifacts in headless Chromium."""
import csv,os,shutil,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]

def verify(browser,name):
    p=browser.new_page(viewport=dict(width=1440,height=995))
    p.set_default_timeout(105000)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
    url=name
    if not name.startswith('http'):
        path=ROOT/(name+'.html')
        url='http://localhost/'+path.name
        def local(route):
            if route.request.url.split('#')[0]==url.split('#')[0]:route.fulfill(path=path,content_type='text/html')
            else:
                errors.append(route.request.url)
                route.abort()
        p.route('**/*',local)
    if name!='MarketDesk':url+='#desk'
    p.goto(url)
    el=p.locator
    el('[data-book="H"]').wait_for()
    if name.startswith('http'):
        with p.expect_response('**/desk.json'):el('[data-do=refresh]').click()
    assert el('[data-book]').count()==10
    if os.environ.get('STRATA_SHOTS'):p.screenshot(path=os.environ['STRATA_SHOTS']+'/desk-'+('web' if name.startswith('http') else name)+'.png')
    for code in 'ABCDEFGHIJ':
        el(f'[data-book="{code}"]').click()
        assert el(f'[data-book="{code}"]').get_attribute('aria-pressed')=='true'
        detail=el('.split section').last.inner_text()
        assert ('Historical comparison' in detail)==(code not in 'FG')
    with p.expect_download() as dl:el('[data-do=export]').click()
    with dl.value.path().open() as f:assert len(list(csv.DictReader(f)))==10
    for title in ['Sources','Markets','Filings','Reports','Portfolios']:
        el(f'[data-page={title}]').click()
        assert el('main section').count()>=2
        if title=='Sources':
            assert el('main select[data-field=ticker] option').count()==504
            assert el('.reading article').count()>1
            if os.environ.get('STRATA_SHOTS'):p.screenshot(path=os.environ['STRATA_SHOTS']+'/sources-web.png')
            el('main select[data-field=ticker]').select_option('AAPL')
            assert el('table button[data-symbol]').count()==1
            assert el('.reading article').count()==el('.reading article button[data-symbol=AAPL]').count()>0
            with p.expect_download() as dl:el('[data-do=export]').click()
            with dl.value.path().open() as file:
                rows=list(csv.DictReader(file))
                assert [r['series_or_ticker'] for r in rows if r['source']=='FINRA']==['AAPL']
            el('main select[data-field=stream]').select_option('BEA')
            assert el('.reading article').count()==0
            el('main [data-do=clear]').click()
            assert el('table button[data-symbol]').count()==503
        if title=='Markets':assert el('article').count()>0 and el('main article a').count()>0
        if title=='Filings':assert el('main td a').count()>0
        for w in (1300,940,811,393,320):
            p.set_viewport_size(dict(width=w,height=950))
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),(name,title,w)
            if w==393 and title=='Sources' and os.environ.get('STRATA_SHOTS'):
                p.screenshot(path=os.environ['STRATA_SHOTS']+'/sources-mobile.png')
            if w==393 and title=='Portfolios' and os.environ.get('STRATA_SHOTS'):
                p.screenshot(path=os.environ['STRATA_SHOTS']+'/desk-mobile.png')
    if name!='MarketDesk':
        el('nav a[href="#paper"]').click()
        el('[data-book]').first.wait_for(state='detached')
        el('nav a[href="#desk"]').click()
        el('[data-book="J"]').wait_for()
    assert not errors,errors
    p.close()
    print(name,'passed',flush=True)

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=shutil.which('chromium'))
        for name in sys.argv[1:] or ['MarketDesk','Strata']:verify(browser,name)
        browser.close()
