"""Incomplete binding drafts and two market strategies sharing one QMT."""
import copy
from pathlib import Path

import pytest

from cfquant.tests.test_133_教程阅读器与Python接口导航 import browser, page, frontend_url, expect
from cfquant.tests.test_140_绑定运行参数页面 import open_bindings, binding_page


def capture_dialog(page, name):
    dialog = page.locator('#bindingDialogOverlay .binding-dialog')
    assert dialog.evaluate('el => el.scrollWidth <= el.clientWidth')
    assert page.locator('#bindingForm .binding-workspace').evaluate('el => el.scrollWidth <= el.clientWidth')
    bounds = dialog.bounding_box()
    assert bounds['y'] >= 0 and bounds['y'] + bounds['height'] <= page.viewport_size['height']
    for button in page.locator('#bindingForm .binding-dialog-actions button').all():
        rect = button.bounding_box()
        assert rect['y'] + rect['height'] <= bounds['y'] + bounds['height']
    folder = Path(__file__).resolve().parents[2] / 'runtime/screenshots'
    folder.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(folder / ('%s-%s.png' % (name, page.viewport_size['width']))))


@pytest.mark.parametrize('finish', ['discard', 'apply'])
def test_incomplete_draft_restores_after_refresh_without_applying_binding(page, frontend_url, finish):
    requests, errors = open_bindings(page, frontend_url)
    stored, calls = {}, []
    def drafts(route):
        body = route.request.post_data_json
        calls.append(body['action'])
        key = body['draft_id']
        if body['action'] == 'save':
            stored[key] = copy.deepcopy(body['draft'])
            result = dict(draft_id=key, saved_at=1)
        elif body['action'] == 'load':
            result = dict(draft_id=key, saved_at=1, draft=stored.get(key))
        else:
            stored.pop(key, None)
            result = dict(deleted=True)
        route.fulfill(json={'ok': True, 'data': result})
    page.route('**/api/account-config/draft', drafts)
    page.locator('#openBindingDialogBtn').click()
    page.locator('#bindingDisplayName').fill('尚未填写完整的绑定')
    binding_page(page, 'account')
    page.locator('#bindingQmtLoginAccount').fill('synthetic-login')
    page.locator('#bindingQmtLoginPassword').fill('synthetic-draft-password')
    page.locator('#saveBindingDraftBtn').click()
    expect(page.locator('#bindingSaveStatus')).to_contain_text('已暂存到本机')
    assert not any(path in ['/api/account-config', '/api/qmt/processes/stop', '/api/qmt/processes/start'] for method, path in requests)
    assert 'synthetic-draft-password' not in page.evaluate('JSON.stringify(localStorage)')
    page.reload()
    page.wait_for_function('state.appStarted')
    page.locator('#restoreBindingDraftBtn').click()
    expect(page.locator('#bindingQmtLoginPassword')).to_have_value('synthetic-draft-password')
    binding_page(page, 'account')
    expect(page.locator('#bindingDisplayName')).to_have_value('尚未填写完整的绑定')
    expect(page.locator('#bindingAccountId')).to_have_value('')
    capture_dialog(page, 'binding-draft')
    if finish == 'discard':
        page.locator('#deleteBindingDraftBtn').click()
        expect(page.locator('#bindingDraftBanner')).to_be_hidden()
        expect(page.locator('#bindingDisplayName')).to_have_value('尚未填写完整的绑定')
    else:
        page.locator('#bindingAccountId').fill('TEST_ONLY')
        page.locator('#bindingQmtDir').fill('D:/QMT-FAKE')
        page.evaluate("fillQmtStrategySettings('binding', {enabled: false})")
        binding_page(page, 'login')
        page.locator('#bindingQmtAutoLogin').uncheck()
        page.route('**/api/account-config', lambda route: route.fulfill(json={
            'ok': True, 'data': {'account': route.request.post_data_json}}))
        page.locator('#bindingForm [type="submit"]').click()
        expect(page.locator('#bindingDialogOverlay')).to_be_hidden()
        expect(page.locator('#resumeBindingDraftBtn')).to_be_hidden()
    assert calls == ['save', 'load', 'delete'] and not stored
    assert not errors


def test_shared_qmt_market_binding_needs_only_main_directory(page, frontend_url):
    _, errors = open_bindings(page, frontend_url)
    page.locator('#openBindingDialogBtn').click()
    page.locator('#bindingDisplayName').fill('共享终端账户')
    page.locator('#bindingAccountId').fill('TEST_ONLY')
    page.locator('#bindingQmtDir').fill('D:/SHARED_QMT/bin.x64')
    page.evaluate("document.querySelector('#bindingQmtAutoLogin').checked = false")
    binding_page(page, 'market')
    page.locator('#bindingMarketRoutingEnabled').check()
    expect(page.locator('#bindingMarketShQmtDir')).to_be_hidden()
    expect(page.locator('#bindingMarketSzQmtDir')).to_be_hidden()
    keys = {'Sh': '2____10501____98101____49____TEST_ONLY____', 'Sz': '2____10502____98102____49____TEST_ONLY____'}
    for market, key in keys.items():
        page.locator('#bindingMarket' + market + 'PositionAccountId').fill(key)
    capture_dialog(page, 'binding-shared-market')
    saved = []
    page.route('**/api/account-config', lambda route: (saved.append(route.request.post_data_json),
        route.fulfill(json={'ok': True, 'data': {'account': route.request.post_data_json}})))
    page.locator('#bindingForm [type="submit"]').click()
    expect(page.locator('#bindingDialogOverlay')).to_be_hidden()
    assert len(saved) == 1 and saved[0]['qmt_strategy']['enabled']
    for market in ['SH', 'SZ']:
        assert saved[0]['market_bridges'][market]['qmt_dir'].replace('\\', '/') == 'D:/SHARED_QMT/bin.x64'
        assert saved[0]['market_bridges'][market]['position_account_key'] == keys[market.title()]
    assert not errors


@pytest.mark.parametrize('explicit_switch', [False, None])
def test_normal_junhong_binding_stays_single_strategy(page, frontend_url, explicit_switch):
    _, errors = open_bindings(page, frontend_url)
    row = dict(account_key='normal-test', account_id='TEST_ONLY', account_type='STOCK', bridge_id='normal-test',
               mode='lite', enabled=True, qmt_dir='D:/君弘君智交易系统/bin.x64', qmt_auto_login={'enabled': False},
               qmt_strategy={'enabled': True, 'live': False, 'autorun': False})
    if explicit_switch is not None:
        row['market_routing_enabled'] = explicit_switch
        row['market_bridges'] = {'SH': {'bridge_id': 'old-sh'}, 'SZ': {'bridge_id': 'old-sz'}}
    page.evaluate("row => { state.accountConfigs[row.account_key] = row; openBindingDialog({accountKey: row.account_key}); }", row)
    page.locator('#bindingDisplayName').fill('君弘交易账户')
    binding_page(page, 'login')
    page.locator('#bindingStrategyAutorun').check()
    expect(page.locator('#bindingMarketRoutingEnabled')).not_to_be_checked()
    saved = []
    page.route('**/api/account-config', lambda route: (saved.append(route.request.post_data_json),
        route.fulfill(json={'ok': True, 'data': {'account': route.request.post_data_json}})))
    page.locator('#bindingForm [type="submit"]').click()
    expect(page.locator('#bindingDialogOverlay')).to_be_hidden()
    assert len(saved) == 1 and saved[0]['qmt_strategy']['enabled']
    assert saved[0]['market_routing_enabled'] is False
    assert not errors
