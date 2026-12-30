"""Optional Chromium test. Validate both offline exports without external requests."""
from pathlib import Path
import os,shutil,sys
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]


def check(page,source):
    issues=[]
    page.on('pageerror',lambda e:issues.append(str(e)))
    page.on('console',lambda m:issues.append(m.text) if m.type=='error' else None)
    page.set_default_timeout(12000)
    standalone=source=='standalone'
    if source in ('standalone','bundle'):
        file=ROOT/('Phase2.html' if standalone else 'Strata.html')
        url='http://localhost/'+file.name
        def local(route):
            if route.request.url.split('#')[0]==url:route.fulfill(path=file,content_type='text/html')
            else:
                issues.append(route.request.url)
                route.abort()
        page.route('**/*',local)
    else:url=source
    page.goto(url+('' if standalone else '#phase2'))
    loc=page.locator
    loc('#plot svg').wait_for()
    assert loc('#list [data-index]').count()==100
    assert 'Entry loss' in loc('#title').inner_text()
    loc('#sort').select_option('cagr')
    assert 'Rank conviction' in loc('#title').inner_text()
    assert '18.88%' in loc('#metrics').inner_text()
    shots=os.getenv('STRATA_SHOTS')
    if shots:page.screenshot(path=shots+'/'+source.split(':')[0]+'.png')
    loc('[data-years="5"]').click()
    assert '30,885' in loc('#metrics').inner_text()
    loc('#plot').press('Home')
    assert '2020' in loc('#chartDate').inner_text()
    loc('#plot').press('End')
    assert '2025' in loc('#chartDate').inner_text()
    loc('[data-view="yearly"]').click()
    assert loc('[data-year]').count()==15
    loc('[data-year="2020"]').click()
    assert 'ARNC' in loc('#tradeDetail').inner_text() and 'Unresolved' in loc('#tradeDetail').inner_text()
    loc('#group').select_option('Selling')
    assert loc('#list [data-index]').count()==20
    loc('#search').fill('#6')
    assert loc('#list [data-index]').count()==1
    loc('#year').select_option('2022')
    assert loc('#review option').count()==12
    loc('#review').select_option(index=4)
    loc('[data-view="journal"]').click()
    assert loc('#content details').count()==10
    loc('#content details summary').last.click()
    loc('[data-view="evidence"]').click()
    assert '18 beat SPY' in loc('#content').inner_text()
    with page.expect_download() as downloaded:
        loc('#download').click()
    assert downloaded.value.path().read_text()==(ROOT/'phase2/summary.csv').read_text()
    loc('[data-view="selling"]').click()
    assert loc('#content tbody tr').count()==40
    loc('[data-jump="86"]').click()
    assert 'Replace trailing stops' in loc('#title').inner_text()
    for width in [1710,1500,1350,1280,950,768,390,340]:
        page.set_viewport_size({'width':width,'height':940})
        page.wait_for_timeout(85)
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),width
        if shots and width==390:page.screenshot(path=shots+'/'+source.split(':')[0]+'-mobile.png')
    loc('#choose').click()
    loc('#search').fill('')
    loc('#group').select_option('Machine learning')
    loc('#list [data-index]').first.click()
    assert 'Machine learning' in loc('#identity').inner_text()
    if not standalone:
        loc('nav a[href="#frequency"]').click()
        page.wait_for_timeout(350)
        loc('nav a[href="#phase2"]').click()
        loc('#plot svg').wait_for()
    assert not issues,issues
    print('Passed',source,flush=True)


if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=shutil.which('chromium'))
        for source in sys.argv[1:] or ['standalone','bundle']:
            page=browser.new_page(viewport={'width':1440,'height':940})
            check(page,source)
            page.close()
        browser.close()

