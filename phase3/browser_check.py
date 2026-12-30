"""Verify the two standalone dashboards, integrated bundle and optional source site."""
from pathlib import Path
import sys,os,csv,shutil
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]


def test(page,mode):
    issues=[]
    loc=page.locator
    page.on('pageerror',lambda e:issues.append(str(e)))
    page.on('console',lambda m:issues.append(m.text) if m.type=='error' else None)
    page.set_default_timeout(15000)
    served=mode.startswith('http')
    full=mode=='Strata' or served
    if served:url=mode
    else:
        file=ROOT/(mode+'.html')
        url='http://localhost/'+file.name
        def local(route):
            if route.request.url.split('#')[0]==url:route.fulfill(path=file,content_type='text/html')
            else:
                issues.append(route.request.url)
                route.abort()
        page.route('**/*',local)
    page.goto(url+('#paper' if full else ''))
    def capture(name):
        p=os.environ.get('STRATA_SHOTS')
        if p:page.screenshot(path=p+'/'+name+'.png')
    def check_width():
        for w in [1700,1320,1050,760,390,320,1440]:
            page.set_viewport_size({'width':w,'height':965})
            page.wait_for_timeout(90)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(mode,w)
    if mode!='Phase3':
        loc('[data-account=B]').wait_for()
        assert loc('[data-account]').count()==7
        assert loc('#refresh').count()==int(served)
        if served:loc('#refresh').click()
        for code in 'ABCDEFG':
            loc('[data-account='+code+']').click()
        loc('[data-account=B]').click()
        assert 'momentum' in loc('#title').inner_text()
        with page.expect_download() as file:
            loc('#download').click()
        with file.value.path().open() as f:rows=list(csv.DictReader(f))
        assert len(rows)==7 and all(row['verified']=='true' for row in rows)
        assert all(not row['last_value_usd'] for row in rows if row['status']=='pending')
        capture('paper')
        check_width()
        if full:loc('nav a[href="#phase3"]').click()
    if mode!='Paper2027':
        loc('#plot svg').wait_for()
        assert loc('#list [data-index]').count()==150
        loc('#sort').select_option('cagr')
        assert '18.78%' in loc('#metrics').inner_text()
        loc('#search').fill('146')
        assert 'Gold and recovery' in loc('#title').inner_text()
        capture('trials')
        loc('[data-years="5"]').click()
        assert '28,384' in loc('#metrics').inner_text()
        for label in ['compare','yearly','trades','journal']:loc('[data-view='+label+']').click()
        assert loc('#content details').count()==15
        loc('[data-view=evidence]').click()
        assert '60 beat SPY' in loc('#content').inner_text()
        with page.expect_download() as file:loc('#download').click()
        assert file.value.path().read_text()==(ROOT/'phase3/summary.csv').read_text()
        check_width()
    if full:
        loc('nav a[href="#phase2"]').click()
        loc('#plot svg').wait_for()
        assert loc('#list [data-index]').count()==100
        loc('nav a[href="#paper"]').click()
        loc('[data-account=B]').wait_for()
    assert not issues,issues
    print('Passed',mode,flush=True)


with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True,executable_path=shutil.which('chromium'))
    for mode in sys.argv[1:] or ['Paper2027','Phase3','Strata']:
        page=browser.new_page(viewport=dict(width=1440,height=965))
        test(page,mode)
        page.close()
    browser.close()

