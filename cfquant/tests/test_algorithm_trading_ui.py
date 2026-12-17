"""Algorithm workbench tests with isolated bindings and intercepted trading requests."""
from cfquant.tests.test_133_教程阅读器与Python接口导航 import browser, page, expect, frontend_url, open_app


def open_trading(page, url):
    configs = {key: dict(account_key=key, bridge_id=key, account_id=account, account_type='STOCK',
                         enabled=key != 'off') for key, account in [('one','123'), ('two','456'), ('off','789')]}
    _, errors = open_app(page, url, setup_required=False, legacy_entry=False, account_configs=configs)
    page.evaluate('hideOnboardingModal({force:true})')
    tasks, writes = [], []
    def respond(route):
        body = route.request.post_data_json
        method = route.request.url.split('/')[-1]
        if method == 'list':
            result = [row for row in tasks if row['account'] == body['account']]
        else:
            writes.append((method, body))
            if method == 'submit':
                result = 'algo_001'
                tasks.append(dict(algo_id=result, config=body, account=body['account'], children=[],
                                  created_at=1780000000, status='WAITING_MARKET', filled_volume=0,
                                  remaining_volume=body['order_volume'], reserved_volume=0, request_key=body['request_key']))
            else:
                result = tasks[0]
                result['status'] = dict(pause='PAUSED', resume='RUNNING', cancel='CANCELLED')[method]
        route.fulfill(json={'ok':True, 'data':result})
    page.route('**/api/trade/algo/*', respond)
    page.locator('.nav-item[data-view="algorithms"]').click()
    expect(page.locator('#algoUpdated')).to_contain_text('已更新')
    page.locator('#algoAuto').uncheck()
    return writes, errors


def fill(page):
    page.locator('#algoForm [name=symbol]').fill('601222.SH')
    page.locator('#algoForm [name=volume]').fill('20000')
    page.locator('#algoForm [name=price]').fill('5.51')
    page.locator('#algoForm summary').click()
    page.locator('#algoForm [name=algoStart]').fill('2099-06-15T09:35')


def test_twap_submit_and_manage(page, frontend_url):
    writes, errors = open_trading(page, frontend_url)
    expect(page.locator('#algoAccount option')).to_have_count(2)
    fill(page)
    expect(page.locator('#algoForm [name=duration]')).to_have_value('3000')
    page.locator('#algoPreview').click()
    expect(page.locator('#algoConfirm')).to_contain_text('20,000')
    assert not writes
    page.locator('#algoCommit').click()
    expect(page.locator('#algoDetail')).to_contain_text('algo_001')
    assert len(writes) == 1
    body = writes[0][1]
    assert body['account'] == dict(account_id='123', account_type='STOCK', account_key='one', bridge_id='one')
    assert (body['algo'],body['price_mode'],body['order_type'],body['limit_price']) == ('TWAP','opponent',23,5.51)
    assert (body['max_child_volume'],body['order_volume'],body['duration_seconds'],body['interval_seconds']) == (200,20000,3000,30)
    assert body['request_key'] and 'participation_rate' not in body
    page.locator('#algoFilter').select_option('done')
    expect(page.locator('#algoList')).to_contain_text('暂无')
    page.locator('#algoFilter').select_option('all')
    expect(page.locator('#algoList')).to_contain_text('601222.SH')
    for method, status in [('pause','已暂停'), ('resume','执行中'), ('cancel','已取消')]:
        page.locator('[data-op="'+method+'"]').click()
        page.locator('#algoCommit').click()
        expect(page.locator('#algoList')).to_contain_text(status)
        assert writes[-1] == (method, {'account':body['account'],'algo_id':'algo_001'})
    expect(page.locator('#algoDetail [data-op]')).to_have_count(0)
    page.locator('#algoAccount').select_option('two')
    expect(page.locator('#algoList')).to_contain_text('暂无')
    expect(page.locator('#algoForm [name=symbol]')).to_have_value('')
    page.reload()
    expect(page.locator('#algoUpdated')).to_contain_text('已更新')
    expect(page.locator('#algoAccount')).to_have_value('two')
    page.locator('#algoAccount').select_option('one')
    expect(page.locator('#algoList')).to_contain_text('已取消')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not errors


def test_algo_validation_and_deduplicated_retry(page, frontend_url):
    writes, errors = open_trading(page, frontend_url)
    fill(page)
    page.locator('#algoForm [name=algoStart]').fill('2099-06-15T14:56')
    page.locator('#algoPreview').click()
    expect(page.locator('#algoMessage')).to_contain_text('时间不足')
    assert not writes
    page.locator('#algoForm [name=algoStart]').fill('2099-06-15T09:35')
    page.locator('.algo-side label').last.click()
    page.locator('#algoForm label:has(input[value=VWAP])').click()
    expect(page.locator('#algoVwap')).to_be_visible()
    page.locator('#algoPreview').click()
    expect(page.locator('#algoConfirm')).to_contain_text('20 个交易日')
    page.keyboard.press('Escape')
    page.locator('#algoForm label:has(input[value=POV])').click()
    page.locator('#algoForm [name=rate]').fill('12')
    attempts = []
    def fail(route):
        attempts.append(route.request.post_data_json)
        route.fulfill(json={'ok':False,'error':'暂未收到回报'}, status=504)
    page.route('**/api/trade/algo/submit', fail)
    for i in range(2):
        page.locator('#algoPreview').click()
        page.locator('#algoCommit').click()
        expect(page.locator('#algoMessage')).to_contain_text('暂未收到回报')
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    assert attempts[0]['order_type'] == 24 and attempts[0]['participation_rate'] == .12
    assert not writes and not errors
