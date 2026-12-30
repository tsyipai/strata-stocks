"""Exercise the Model lab in Chromium. Usage: python lab/browser_check.py bundle"""
import csv
import os
from pathlib import Path
import shutil
import sys

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def interactions(page):
    page.wait_for_selector('.lab-chart svg')
    click = page.click

    def capture(suffix):
        if folder := os.getenv('CAPTURES'):
            page.screenshot(path=Path(folder) / f'lab-{suffix}.png')

    def ending():
        raw = page.locator('.lab-summary strong').first.inner_text()
        return float(raw.removeprefix('$').replace(',', ''))

    def export(group):
        with page.expect_download() as event:
            click(f'[data-lab-export="{group}"]')
        with open(event.value.path(), encoding='utf-8') as f:
            return list(csv.DictReader(f))

    def check_models():
        click('[data-lab-breakdown="all"]')
        rows = page.locator('.lab-compare tbody tr')
        assert rows.count() == page.locator('[data-lab-model]').count() + 4
        assert rows.first.locator('td').nth(1).inner_text() == page.locator('.lab-summary strong').first.inner_text()
        names = page.locator('[data-lab-model] span:first-of-type').all_inner_texts()
        returns = page.locator('[data-lab-model] span:last-child').all_inner_texts()
        table = dict(zip(rows.locator('td:first-child').all_inner_texts(),
                         rows.locator('td:nth-child(3)').all_inner_texts(), strict=True))
        assert len(table) == rows.count()
        assert {'SPY', 'QQQ', 'Original Strata', 'Prior top 10'} <= table.keys()
        assert {name: table[name] for name in names} == dict(zip(names, returns, strict=True))

    def read_pct(text):
        return float(text.replace('−', '-').strip('%')) / 100

    def check_diagnostics():
        panel = page.locator('.lab-audit')
        assert not panel.locator('table').is_visible()
        panel.locator('summary').press('Enter')
        assert panel.locator('table').is_visible()
        assert '2021–2025' in panel.locator('summary').inner_text()
        with (ROOT/'lab/results/sensitivity.csv').open() as f:
            checks = list(csv.DictReader(f))
        for row, source in zip(panel.locator('tbody tr').all(), checks, strict=True):
            name, *values = row.locator('td').all_inner_texts()
            assert name == source['scenario']
            for shown, key in zip(values, ['total', 'stress', 'drawdown'], strict=True):
                assert abs(read_pct(shown) - float(source[key])) < .000051
        with (ROOT/'lab/results/random.csv').open() as f:
            trials = sorted(float(row['return']) for row in csv.DictReader(f))
        assert f'{len(trials):,}' in panel.inner_text()
        for shown, q in zip(panel.locator('dd').all_inner_texts(), [.05, .5, .95], strict=True):
            index = q * (len(trials) - 1)
            i = int(index)
            value = trials[i] + (index - i) * (trials[i + 1] - trials[i])
            assert abs(read_pct(shown) - value) < .000051
        with (ROOT/'lab/results/test.csv').open() as f:
            baseline = next(float(r['total']) for r in csv.DictReader(f) if r['model'] == 'ensemble')
        below = sum(value < baseline for value in trials) / len(trials)
        assert abs(read_pct(panel.locator('p b').inner_text()) - below) < .000051
        fixed = panel.inner_text()
        page.select_option('[data-lab-period]', '2024-2024')
        assert panel.inner_text() == fixed
        check_models()
        page.select_option('[data-lab-period]', '2021-2025')
        panel.locator('summary').click()
        assert not panel.locator('table').is_visible()

    capture('desktop')
    assert page.locator('[data-lab-model="ensemble"][aria-pressed=true]').count() == 1
    assert page.locator('.lab-compare tbody tr').count() == 5
    assert page.locator('[data-lab-year]').count() == 5
    for symbol in ['MSFT','AAPL','NVDA']:
        page.select_option('[data-lab-extra]',symbol)
        assert page.locator('.lab-compare tbody tr').count()==6
        assert symbol in page.locator('.lab-compare tbody tr').last.inner_text()
        assert 'hindsight' in page.locator('.lab-hindsight').inner_text()
    page.select_option('[data-lab-extra]','')
    assert 'NaN' not in page.inner_text('.model-lab')
    click('[data-lab-breakdown="annual"]')
    cells = page.locator('.lab-compare tbody tr').first.locator('td').all_inner_texts()
    assert cells[1:] == page.locator('[data-lab-year] span').all_inner_texts()
    check_models()
    check_diagnostics()
    assert 'Tickers' in page.inner_text('.lab-stats')
    click('[data-lab-breakdown="summary"]')
    for mode in ['ratios', 'drawdowns', 'values']:
        click(f'[data-lab-mode="{mode}"]')
        page.hover('.lab-chart')
        assert page.is_visible('.lab-chart .tip')
        page.press('.lab-chart', 'ArrowLeft')
        assert page.is_visible('.lab-chart .tip')
        page.press('.lab-chart', 'Escape')
        assert not page.is_visible('.lab-chart .tip')
    for target in ['original', 'leaders']:
        click(f'[data-lab-line="{target}"]')
        assert page.get_attribute(f'[data-lab-line="{target}"]', 'aria-pressed') == 'true'
    page.hover('.lab-chart')
    assert page.locator('.lab-chart .tip div').count() == 5

    for choice in page.locator('[data-lab-model]').all():
        ident = choice.get_attribute('data-lab-model')
        choice.click()
        assert page.input_value('[data-lab-choice]') == ident
        assert 1 <= page.locator('[data-lab-stock]').count() <= 20
    page.select_option('[data-lab-choice]', 'ensemble')
    click('[data-lab-year="2022"]')
    assert page.is_visible('[data-lab-year="2022"][aria-pressed=true]')
    click('[data-lab-stock="0"] button')
    assert page.locator('#lab-detail-0 .factor').count() >= 5
    assert page.is_visible('#lab-detail-0')
    capture('ranks')
    click('[data-lab-stock="0"] button')
    assert not page.is_visible('#lab-detail-0')
    current = export('current')
    assert {r['year'] for r in current} == {'2022'}
    assert len(current) == page.locator('[data-lab-stock]').count()
    all_picks = export('all')
    assert current == [r for r in all_picks if r['year'] == '2022']
    for year in range(2021, 2026):
        picks = [r for r in all_picks if int(r['year']) == year]
        assert 1 <= len(picks) <= 20 and len({r['ticker'] for r in picks}) == len(picks)
        assert abs(sum(float(r['initial_weight']) for r in picks) - 1) < 1e-7

    page.select_option('[data-lab-period]', '2023-2023')
    expected = ending()
    click('[data-lab-sim]')
    form = page.locator('.model-lab dialog form')
    form.locator('[name=capital]').fill('25000')
    form.locator('[name=start]').select_option('2024')
    form.locator('.primary').click()
    assert form.locator('.error').is_visible()
    form.locator('[name=start]').select_option('2023')
    form.locator('.primary').click()
    assert abs(ending() - 2.5 * expected) < .02
    click('[data-lab-sim]')
    click('[data-lab-defaults]')
    form.locator('.primary').click()
    assert page.input_value('[data-lab-period]') == '2021-2025'
    page.select_option('[data-lab-period]', '2026-2026')
    assert page.locator('[data-lab-year]').count() == 1
    assert page.is_visible('[data-lab-year="2026"]')
    page.select_option('[data-lab-period]', '2021-2025')
    check_models()
    click('.lab-audit summary')
    for width in (1190, 1024, 852, 720, 390, 320):
        page.set_viewport_size({'width': width, 'height': 940})
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), width
        assert page.is_visible('.lab-audit table')
        assert page.is_visible('[data-lab-breakdown="all"][aria-pressed=true]')
        page.wait_for_function('''() => document.querySelector('.lab-chart svg').width.baseVal.value
            === document.querySelector('.lab-chart').clientWidth''')
        if width == 390:
            page.evaluate('scrollTo(0,0)')
            capture('mobile')
            click('[data-lab-jump="picks"]')
            click('[data-lab-stock="0"]')
            assert page.is_visible('#lab-detail-0 .lab-bars')
            capture('mobile-ranks')


def check(page, source):
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('response', lambda r: errors.append(r.url) if r.status >= 400 else None)
    page.set_default_timeout(6500)
    url = source
    if source == 'bundle':
        url = 'http://localhost/Strata.html'

        def isolated(route):
            if route.request.url.split('#')[0] == url:
                route.fulfill(path=ROOT/'Strata.html', content_type='text/html')
            else:
                errors.append(route.request.url)
                route.abort()
        page.route('**/*', isolated)
    page.goto(url.split('#')[0] + '#lab')
    interactions(page)
    page.set_viewport_size({'width':1440,'height':940})
    page.click('nav a[href="#training"]')
    page.wait_for_selector('.walk-training')
    assert page.locator('.lab-training tbody tr').count()==5
    assert page.locator('[data-lab-model]').count()==6
    assert page.locator('.lab-training tbody tr').first.locator('td').nth(4).inner_text()=='51,211'
    assert '35.9%' in page.locator('.walk-training').nth(1).inner_text() or '35.93%' in page.locator('.walk-training').nth(1).inner_text()
    assert page.locator('.walk-training a[href^="https://www.sec.gov"]').count()==8
    assert page.locator('.lab-summary strong').first.inner_text()=='$13,222.67'
    assert '1 of 12 beat SPY' in page.locator('.lab-allocation').inner_text()
    if folder:=os.getenv('CAPTURES'):
        page.evaluate('scrollTo(0,0)')
        page.screenshot(path=Path(folder)/'training.png')
    with (ROOT/'lab/results/walk/costs.csv').open() as f:
        targets={(r['model'],r['bps']):float(r['ending']) for r in csv.DictReader(f)}
    for bps in ['50','0','25','10']:
        page.click('[data-lab-sim]')
        page.select_option('.model-lab select[name=bps]',bps)
        page.click('.model-lab form .primary')
        for option in page.locator('[data-lab-model]').all():
            ident=option.get_attribute('data-lab-model')
            option.click()
            simulated=float(page.locator('.lab-summary strong').first.inner_text().replace('$','').replace(',',''))
            assert abs(targets[ident,bps]-simulated)<.011, (ident,bps,simulated)
    page.click('[data-lab-model="annual"]')
    page.select_option('[data-lab-period]','2026-2026')
    assert 'Pending' in page.locator('.lab-training tbody').inner_text()
    assert '80,486' in page.locator('.walk-note').inner_text()
    page.select_option('[data-lab-period]','2021-2025')
    for width in [1321,1190,990,851,720,390,320]:
        page.set_viewport_size({'width':width,'height':940})
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), ('training',width)
        if width==390 and folder:
            page.evaluate('scrollTo(0,0)')
            page.screenshot(path=Path(folder)/'training-mobile.png')
    page.set_viewport_size({'width':1440,'height':940})
    page.click('nav a[href="#targets"]')
    page.wait_for_selector('.lab-paper')
    assert page.locator('.lab-summary strong').first.inner_text()=='$14,523.23'
    assert '2,467' in page.locator('.lab-training').inner_text()
    assert '2027 paper account' in page.locator('.lab-paper').inner_text()
    assert page.locator('[data-lab-stock]').count()==12
    if folder:
        page.evaluate('scrollTo(0,0)')
        page.screenshot(path=Path(folder)/'targets.png')
    page.click('[data-lab-year="2021"]')
    page.locator('[data-lab-stock] button').first.click()
    assert 'SEC:' in page.locator('#lab-detail-0').inner_text()
    with page.expect_download() as ex:
        page.click('[data-lab-export="all"]')
    with open(ex.value.path(),encoding='utf-8') as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==60 and all('beat_prob' in r and float(r['downside'])>=0 for r in rows)
    page.click('.trailing summary')
    assert '31.66%' in page.locator('.trailing').inner_text()
    page.click('.lab-training .forecast-audit summary')
    assert page.locator('.lab-training .forecast-audit table').first.is_visible()
    page.click('[data-lab-model="frozen"]')
    page.click('[data-lab-model="blend"]')
    page.click('[data-lab-sim]')
    page.select_option('.model-lab select[name=bps]','50')
    page.click('.model-lab form .primary')
    assert float(page.locator('.lab-summary strong').first.inner_text().replace('$','').replace(',',''))<14523
    page.select_option('[data-lab-period]','2026-2026')
    for width in [1366,1190,990,851,720,390,320]:
        page.set_viewport_size({'width':width,'height':940})
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), ('targets',width)
        if width==390 and folder:
            page.evaluate('scrollTo(0,0)')
            page.screenshot(path=Path(folder)/'targets-mobile.png')
    page.click('nav a[href="#overview"]')
    page.wait_for_selector('#chart svg')
    page.click('nav a[href="#lab"]')
    page.wait_for_selector('.lab-chart svg')
    assert not errors, errors
    print('PASSED', source)


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, executable_path=shutil.which('chromium'))
        for arg in sys.argv[1:] or ['bundle']:
            page = browser.new_page(viewport={'width': 1440, 'height': 940})
            check(page, arg)
            page.close()
        browser.close()
