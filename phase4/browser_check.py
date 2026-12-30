"""Run with Playwright and Chromium for the offline files and optional local website."""
import csv,os,shutil,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]

def verify(browser,name):
    p=browser.new_page(viewport=dict(width=1360,height=990))
    p.set_default_timeout(35000)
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
    if name!='Phase4':url+='#phase4'
    p.goto(url)
    el=p.locator
    el('#gauntlet').wait_for()
    assert el('#count').inner_text()=='200 of 200'
    assert '163' in el('#identity').inner_text()
    assert 'Stress rank 1 of 200' in el('#content').inner_text()
    if os.environ.get('STRATA_SHOTS'):p.screenshot(path=os.environ['STRATA_SHOTS']+'/board.png')
    for k in ['omit','stressCagr','zeroCagr','omitStress','cagr']:
        el('[data-stress='+k+']').click()
        assert el('#sort').input_value()==k
    assert '144' in el('#identity').inner_text()
    el('#group').select_option('Re-entry')
    assert el('#count').inner_text()=='30 of 200'
    el('#search').fill('76')
    assert 'Checks outside' in el('#content').inner_text()
    el('[data-years="5"]').click()
    el('#plot').press('ArrowLeft')
    for k in ['compare','yearly','trades','journal','evidence','stress']:
        el('[data-view='+k+']').click()
        assert el('#content').inner_text()
        if k=='trades':
            el('#year').select_option('2019')
            assert el('#review option').count()==12
            el('#review').select_option(index=1)
    with p.expect_download() as dl:el('#download').click()
    with dl.value.path().open() as f:assert len(list(csv.DictReader(f)))==200
    el('#search').fill('otherxyz')
    el('#reset').click()
    for w in (1500,1200,960,870,650,393,320):
        p.set_viewport_size(dict(width=w,height=1050))
        p.wait_for_timeout(100)
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),(name,w)
        if w==393 and os.environ.get('STRATA_SHOTS'):p.screenshot(path=os.environ['STRATA_SHOTS']+'/mobile.png')
    el('#choose').click()
    el('#search').fill('163')
    el('#list button').first.click()
    assert '163' in el('#identity').inner_text()
    if name!='Phase4':
        p.set_viewport_size(dict(width=1360,height=990))
        p.evaluate("location.hash='paper'")
        el('[data-account=B]').wait_for()
        assert el('[data-account]').count()==7
        p.evaluate("location.hash='phase3'")
        el('#count').wait_for()
        assert el('#count').inner_text()=='150 of 150'
    assert not errors,errors
    p.close()
    print(name,'passed',flush=True)

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=shutil.which('chromium'))
        for name in sys.argv[1:] or ['Phase4','Strata']:verify(browser,name)
        browser.close()
