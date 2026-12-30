"""Optional headless browser checks with Chromium and Playwright."""
import csv, os, shutil, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]

def check(page, url):
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('response',lambda r:errors.append(str(r.url)) if r.status>=400 else None)
    page.set_default_timeout(4000)
    if url=='bundle':
        # Supply the project's HTML as a response to an isolated browser context.
        # Only the one bundled document may load. No network dependency.
        url='http://localhost/Strata.html'
        def bundled(route):
            if route.request.url.split('#')[0]==url:
                route.fulfill(path=ROOT/'Strata.html',content_type='text/html')
            else:
                errors.append(route.request.url)
                route.abort()
        page.route('**/*',bundled)
    page.goto(url)
    page.wait_for_selector('#chart')
    click=page.click
    def capture(name):
        if os.getenv('CAPTURES'):
            page.wait_for_timeout(180)
            page.screenshot(path=Path(os.environ['CAPTURES'])/(name+'.png'))
    capture('desktop')
    assert '$16,454.11' in page.inner_text('.metrics')
    with (ROOT/'results'/'holdout.csv').open() as f:
        for row,k in zip(csv.DictReader(f),['picks','leaders','SPY','QQQ']):
            vals=page.evaluate('k=>[run(k).end, run(k).draw, run(k).vol, run(k).cagr]',k)
            for x,col in zip(vals,['ending_10000','max_drawdown','volatility','annualized']):
                assert abs(x-float(row[col]))<.00001,(k,col,x,row[col])
    page.hover('#chart')
    assert page.is_visible('.tip')
    click('[data-chart=return]')
    click('[data-line=SPY]')
    click('[data-compare]')
    page.select_option('select[name=ticker]','NVDA')
    click('#compare-form button')
    assert page.is_visible('[data-line=NVDA]')
    click('[data-comparison=stocks]')
    assert 'NVDA' in page.inner_text('#comparison')
    click('[data-sim]')
    page.fill('[name=capital]','24000')
    page.fill('[name=bps]','0')
    page.select_option('[name=start]','2025')
    page.select_option('[name=end]','2023')
    click('#run button.primary')
    assert page.is_visible('#modal .error')
    page.select_option('[name=end]','2025')
    click('#run button.primary')
    assert '$28,' in page.inner_text('.metrics')
    click('[data-period]')
    click('[data-range="2021-2025"]')
    click('[data-sim]')
    click('[data-default]')
    click('#run button.primary')
    assert '$16,454.11' in page.inner_text('.metrics')
    click('[data-downloads]')
    with page.expect_download() as event:
        click('[data-export=daily]')
    with open(event.value.path()) as f:
        rows=list(csv.reader(f))
        assert len(rows)==1257 and rows[-1][0]=='2025-12-31',len(rows)
    page.select_option('#top select','2026')
    click('.more')
    page.wait_for_selector('.holdings')
    capture('picks')
    assert page.locator('.holdings tbody tr').count()==12
    click('[data-sort=ret]')
    page.locator('button.asset').first.click()
    assert page.locator('.factor').count()==5
    capture('detail')
    click('[data-research]')
    page.wait_for_selector('#entries')
    click('[data-add]')
    page.fill('input[name=ticker]','CAT')
    page.fill('textarea','Product recall <b>test</b>')
    click('#add-item button')
    assert 'Negative keywords' in page.inner_text('#entries')
    page.reload()
    page.wait_for_selector('#entries')
    capture('feed')
    click('[data-feed=social]')
    assert 'Product recall <b>test</b>' in page.inner_text('#entries')
    click('[data-remove]')
    click('[data-add]')
    page.set_input_files('#import',{'name':'tweets.js','mimeType':'application/javascript',
         'buffer':b'window.YTD.tweets.part0 = [{"tweet":{"full_text":"$IBM raises guidance"}}];'})
    page.wait_for_selector('[data-remove]')
    assert 'Positive keywords' in page.inner_text('#entries')
    click('[data-remove]')
    for width in [1280,1024,844,720,390,320]:
        page.set_viewport_size({'width':width,'height':900})
        for key in ['picks','feed','methodology','overview']:
            click('nav [href="#'+key+'"]')
            page.wait_for_selector('nav [href="#'+key+'"][aria-current]')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,key)
            if width==390:
                capture(key+'-mobile')
    click('[data-period]')
    click('[data-range="2026-2026"]')
    assert '2026' in page.inner_text('.pagehead')
    assert not errors,errors
    print('PASSED',url)

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=shutil.which('chromium'))
        for url in sys.argv[1:] or ['bundle']:
            page=browser.new_page(viewport={'width':1440,'height':940})
            check(page,url)
            page.close()
        browser.close()
