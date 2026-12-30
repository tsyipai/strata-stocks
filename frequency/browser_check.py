"""Check controls, downloads, navigation and layout on the served and isolated dashboards."""
from pathlib import Path
import os
import csv
import sys
import shutil
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent.parent


def check(page,source):
    problems=[]
    page.on('pageerror',lambda err:problems.append(str(err)))
    page.on('console',lambda msg:problems.append(msg.text) if msg.type=='error' else None)
    page.set_default_timeout(7000)
    standalone=source=='standalone'
    if source in ['bundle','standalone']:
        file=ROOT/('Trading-frequency.html' if standalone else 'Strata.html')
        url='http://localhost/'+file.name
        def local(route):
            if route.request.url.split('#')[0]==url:
                route.fulfill(path=file,content_type='text/html')
            else:
                problems.append(route.request.url)
                route.abort()
        page.route('**/*',local)
    else:url=source
    page.goto(url+'#frequency')
    page.wait_for_selector('#comparison .bars')
    assert '131.58%' in page.locator('#comparison').inner_text()
    assert page.locator('#matrix tbody tr').count()==9
    assert page.locator('#reviews details').count()==12
    if (folder:=os.getenv('CAPTURES')) and not standalone:
        page.screenshot(path=Path(folder)/'desktop.png')
    page.click('#matrix [data-rule="sales_growth"]')
    assert '182.96%' in page.locator('#comparison').inner_text()
    page.click('#comparison [data-schedule="rotate:4"]')
    assert page.locator('#schedule').input_value()=='rotate:4'
    assert page.locator('#reviews details').count()==4
    page.click('#monthly [data-schedule="buffer:12"]')
    page.select_option('#rule','momentum_skip')
    assert '171.80%' in page.locator('#comparison').inner_text()
    page.select_option('#window','2011-25')
    assert page.locator('#detail tbody tr').count()==15
    page.click('#detail [data-year="2012"]')
    assert page.locator('#year').input_value()=='2012'
    assert '2011-12-30' in page.locator('#reviews').inner_text()
    page.select_option('#year','2014')
    page.click('[data-measure="stress"]')
    assert '0.50%' in page.locator('#count').inner_text()
    assert '344.52%' in page.locator('#cash-check').inner_text()
    page.click('#impact-title')
    assert 'Fees' in page.locator('#impact').inner_text()
    page.click('[data-measure="cagr"]')
    assert 'annualized' in page.locator('#count').inner_text()
    for kind,n in [('reviews',180),('results',288)]:
        with page.expect_download() as event:
            page.click(f'[data-export="{kind}"]')
        with Path(event.value.path()).open() as f:
            assert len(list(csv.DictReader(f)))==n
    for width in (1600,1531,1344,1211,1140,970,725,390,320):
        page.set_viewport_size(dict(width=width,height=920))
        if not standalone:
            page.click('nav [href="#overview"]')
            page.wait_for_selector('#chart')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,'overview')
            page.click('nav [href="#frequency"]')
            page.wait_for_selector('#matrix tbody')
        page.select_option('#schedule','immediate:12')
        page.select_option('#window','2011-25')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,'frequency')
        if width==390 and folder and not standalone:
            page.evaluate('window.scrollTo(0,0)')
            page.screenshot(path=Path(folder)/'mobile.png')
    assert not problems,problems
    print('Passed',source,flush=True)


if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=shutil.which('chromium'))
        for source in sys.argv[1:] or ['standalone','bundle']:
            page=browser.new_page(viewport={'width':1440,'height':940})
            check(page,source)
            page.close()
        browser.close()
