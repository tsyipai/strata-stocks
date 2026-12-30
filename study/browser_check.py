"""Smoke-test both the self-contained file and the served dashboard."""
from pathlib import Path
import shutil
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def check(page, url):
    issues=[]
    page.on('pageerror',lambda error:issues.append(str(error)))
    if url=='bundle':
        url='http://localhost/Strata.html'
        def isolated(route):
            if route.request.url.split('#')[0]==url:
                route.fulfill(path=ROOT/'Strata.html',content_type='text/html')
            else:
                issues.append(route.request.url)
                route.abort()
        page.route('**/*',isolated)
    page.goto(url+'#campaign')
    page.wait_for_selector('#trial')
    assert page.locator('#all tbody tr').count()==50
    assert page.locator('#trial').input_value()=='4'
    assert '151.18%' in page.locator('#metrics').inner_text()
    assert 'META' in page.locator('#impact').inner_text()
    assert '89.63%' in page.locator('#filing-audit').inner_text()
    for ref, val in [('original','45.23%'),('qqq','101.77%'),('control','45.23%'),('spy','95.39%')]:
        page.select_option('#ref',ref)
        assert val in page.locator('#metrics').inner_text()
    page.select_option('#cost','stress')
    assert '151.18%' not in page.locator('#metrics').inner_text()
    page.click('[data-id="17"]')
    assert '29.33%' in page.locator('#filing-audit').inner_text()
    assert 'no fit' in page.locator('#timing').inner_text()
    page.select_option('#year','2025')
    assert 'MU' in page.locator('#picks').inner_text()
    page.click('[data-open="41"]')
    assert page.locator('#picks tbody tr').count()==20
    page.select_option('#year','2022')
    assert '2021-12-30' in page.locator('#timing').inner_text()
    page.click('[data-open="31"]')
    assert 'samples' in page.locator('#timing').inner_text()
    for key,name in [('csv','results'),('holdings','holdings'),('yearly','annual'),('audited','confirmed')]:
        with page.expect_download() as d:
            page.click('[data-export="'+key+'"]')
        assert Path(d.value.path()).read_bytes()==(ROOT/'study'/(name+'.csv')).read_bytes()
    page.click('#journal details:first-child summary')
    assert page.locator('#journal details').count()==5
    for w in (1440,1361,1280,1040,900,766,425,390,320):
        page.set_viewport_size({'width':w,'height':960})
        for section in ('overview','campaign'):
            page.click('nav a[href="#'+section+'"]')
            page.wait_for_selector('nav a[aria-current][href="#'+section+'"]')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(section,w)
    page.select_option('#trial','50')
    assert 'correlation' in page.locator('#headline').inner_text()
    assert not issues,issues
    print('Passed',url)


if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=shutil.which('chromium'))
        for url in sys.argv[1:] or ['bundle']:
            page=browser.new_page(viewport={'width':1440,'height':940})
            check(page,url)
            page.close()
        browser.close()
