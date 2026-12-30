"""Run with Playwright and Chromium for the offline files and optional local website."""
import csv,os,shutil,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]

def verify(browser,name):
    p=browser.new_page(viewport=dict(width=1360,height=990))
    p.set_default_timeout(90000)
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
    if name!='Phase5':url+='#phase5'
    p.goto(url)
    el=p.locator
    el('#gauntlet').wait_for()
    assert el('#count').inner_text()=='250 of 250'
    assert el('#group option').count()==9
    assert 'Stress rank 1 of 250' in el('#content').inner_text()
    assert '7 of 40 did' in el('#content').inner_text()
    if os.environ.get('STRATA_SHOTS'):p.screenshot(path=os.environ['STRATA_SHOTS']+'/phase5-board.png')
    for k in ['omit','stressCagr','zeroCagr','omitStress','cagr']:
        el('[data-stress='+k+']').click()
        assert el('#sort').input_value()==k
    el('#sort').select_option('minPeriodGap')
    assert 'pp' in el('#list button').first.inner_text()
    el('#group').select_option('Earnings and insiders')
    assert el('#count').inner_text()=='40 of 250'
    el('#search').fill('#1')
    assert el('#count').inner_text()=='1 of 250'
    assert 'Trial 1' in el('#identity').inner_text()
    assert el('[data-period]').count()==3
    el('[data-period=middle]').click()
    assert '2016–2020' in el('#caption').inner_text()
    for key,span in [('early','2011–2015'),('5','2021–2025'),('15','2011–2025')]:
        el(f'[data-years="{key}"]').click()
        assert span in el('#caption').inner_text()
    el('#plot').press('ArrowLeft')
    el('[data-view=compare]').click()
    assert el('[data-jump]').count()==40
    el('[data-view=yearly]').click()
    assert el('[data-showyear]').count()==15
    el('[data-showyear="2019"]').click()
    assert el('#year').input_value()=='2019'
    assert el('#review option').count()==12
    el('#review').select_option(index=1)
    assert 'Net change' in el('#tradeDetail').inner_text()
    with p.expect_download() as dl:el('#historyExport').click()
    with dl.value.path().open() as f:
        rows=list(csv.DictReader(f))
    assert len([r for r in rows if r['status']=='Review'])==180
    assert all(r['trial']=='1' for r in rows) and any(r['contribution_usd'] for r in rows)
    for k in ['journal','evidence','stress']:
        el('[data-view='+k+']').click()
        assert el('#content').inner_text()
        if k=='journal':assert el('#content details').count()==25
    with p.expect_download() as dl:el('#download').click()
    with dl.value.path().open() as f:assert len(list(csv.DictReader(f)))==250
    el('#group').select_option('Machine learning')
    el('#search').fill('81')
    el('[data-view=evidence]').click()
    assert 'Forecast quality · M01' in el('#content').inner_text()
    el('[data-view=stress]').click()
    el('#search').fill('otherxyz')
    el('#reset').click()
    for w in (1500,1200,960,870,650,393,320):
        p.set_viewport_size(dict(width=w,height=1050))
        p.wait_for_timeout(100)
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),(name,w)
        if w==393 and os.environ.get('STRATA_SHOTS'):p.screenshot(path=os.environ['STRATA_SHOTS']+'/phase5-mobile.png')
    el('#choose').click()
    el('#search').fill('250')
    el('#list button').first.click()
    assert '250' in el('#identity').inner_text()
    assert not errors,errors
    p.close()
    print(name,'passed',flush=True)

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=shutil.which('chromium'))
        for name in sys.argv[1:] or ['Phase5','Strata']:verify(browser,name)
        browser.close()
