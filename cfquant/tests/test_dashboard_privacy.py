"""Global display masking must never change account identities or trading data."""
import json

from cfquant.tests.test_133_教程阅读器与Python接口导航 import (
    browser, page, expect, frontend_url, open_app,
)


ACCOUNT = '28881234'
SYMBOL = '601999.SH'
NAME = '隐私示例股'
CONFIG = {'account_id': ACCOUNT, 'account_type': 'STOCK', 'display_name': '隐私测试账号',
          'bridge_id': 'privacy_fixture', 'qmt_dir': 'D:/QMT_fixture', 'mode': 'ctypes',
          'qmt_auto_login': {'enabled': False, 'login_account': '98881234'}}


def open_console(page, frontend_url):
    requests, errors = open_app(page, frontend_url, setup_required=False, legacy_entry=False,
                                account_configs={'saved': CONFIG})
    page.evaluate('hideOnboardingModal({force:true}); closeBindingDialog();')
    seed(page)
    return requests, errors


def seed(page, balance=1234567.89, volume=3900):
    page.evaluate('''values => {
      const asset = {data:{balance:values.balance, available:12345.67, market_value:98765.43, position_profit:-432.10}};
      const positions = {data:[{stock_code:'601999.SH', instrument_name:'隐私示例股', volume:values.volume,
        can_use_volume:3100, open_price:23.45, market_value:98765.43, position_profit:-432.10}]};
      renderAsset(asset); renderPositions(positions);
      renderPairVerification({account:{asset, positions}});
      renderOrders({data:[{stock_code:'601999.SH', instrument_name:'隐私示例股', order_id:'8100923456',
        order_volume:values.volume, traded_volume:100, order_status:50, order_time:1730000000}]});
      renderTrades({data:[{stock_code:'601999.SH', instrument_name:'隐私示例股', price:23.45,
        volume:100, trade_amount:2345, traded_time:1730000000}]});
    }''', {'balance': balance, 'volume': volume})


def test_switch_masks_binding_assets_positions_and_recovers_latest_refresh(page, frontend_url):
    requests, errors = open_console(page, frontend_url)
    toggle = page.get_by_role('switch', name='隐私保护', exact=True)
    expect(toggle).to_have_attribute('aria-checked', 'false')
    expect(page.locator('#positionsBody td').nth(0)).to_have_text(SYMBOL)
    expect(page.locator('#positionsBody td').nth(1)).to_have_text(NAME)
    original = page.locator('#assetGrid strong').first.inner_text()
    original_profit_color = page.locator('#positionsBody .num').last.evaluate('n => getComputedStyle(n).color')
    assert original != '***'
    selected = page.locator('#accountInput').input_value()
    account_before = page.evaluate('state.accountId')

    toggle.click()
    expect(toggle).to_have_attribute('aria-checked', 'true')
    expect(page.locator('#assetGrid strong')).to_have_text(['***'] * 4)
    expect(page.locator('#pairAssetGrid strong')).to_have_text(['***'] * 4)
    for body in ['#positionsBody', '#tradePositionsBody', '#pairPositionsBody']:
        expect(page.locator(body + ' td').nth(0)).to_have_text('60****.SH')
        expect(page.locator(body + ' td').nth(1)).to_have_text('隐***')
        expect(page.locator(body + ' td').nth(2)).to_have_text('***')
    expect(page.locator('.binding-account-cell strong').first).to_have_text('****')
    expect(page.locator('#accountInput option:checked')).to_have_text('****')
    assert page.locator('#accountInput').input_value() == selected
    assert page.evaluate('state.accountId') == account_before
    assert page.evaluate('state.accountConfigs.saved.account_id') == ACCOUNT
    assert page.locator('#positionsBody .num').last.evaluate('n => getComputedStyle(n).color') != original_profit_color

    seed(page, 765432.10, 4700)
    expect(page.locator('#assetGrid strong').first).to_have_text('***')
    expect(page.locator('#positionsBody td').nth(2)).to_have_text('***')
    toggle.click()
    expect(page.locator('#assetGrid strong').first).to_have_text(page.evaluate('money(765432.10)'))
    expect(page.locator('#positionsBody td').nth(2)).to_have_text('4700')
    expect(page.locator('#positionsBody td').nth(0)).to_have_text(SYMBOL)
    assert page.locator('#positionsBody .num').last.evaluate('n => getComputedStyle(n).color') == original_profit_color
    assert all(method == 'GET' for method, _ in requests)
    assert not errors


def test_native_account_confirmation_is_masked_and_cancelling_is_read_only(page, frontend_url):
    requests, errors = open_console(page, frontend_url)
    messages = []
    def cancel(dialog):
        messages.append(dialog.message)
        dialog.dismiss()
    page.on('dialog', cancel)
    page.get_by_role('switch', name='隐私保护', exact=True).click()
    page.evaluate('removeBindingAccount(state.accountId, state.accountType, state.accountKey)')
    assert messages and ACCOUNT not in messages[0] and '****' in messages[0]
    assert '隐私测试账号' not in messages[0]
    assert all(method == 'GET' for method, _ in requests)
    assert not errors


def test_algorithm_requests_keep_real_values_when_private(page, frontend_url):
    # This fixture intercepts every algorithm request; it never connects to QMT.
    from cfquant.tests.test_algorithm_trading_ui import open_trading, fill
    writes, errors = open_trading(page, frontend_url)
    page.get_by_role('switch', name='隐私保护', exact=True).click()
    expect(page.locator('#algoAccount option:checked')).to_have_text('****')
    fill(page)
    page.locator('#algoPreview').click()
    expect(page.locator('#algoConfirm dd').first).to_have_text('***')
    page.locator('#algoCommit').click()
    expect(page.locator('#algoList button').first).to_have_text('60****.SH')
    expect(page.locator('#algoDetail dd').first).to_have_text('***')
    assert len(writes) == 1
    body = writes[0][1]
    assert body['account']['account_id'] == '123'
    assert body['stock_code'] == '601222.SH'
    assert body['order_volume'] == 20000 and body['limit_price'] == 5.51
    page.get_by_role('switch', name='隐私保护', exact=True).click()
    expect(page.locator('#algoList button').first).to_have_text('601222.SH')
    assert not errors


def test_privacy_masks_forms_titles_and_raw_json_without_changing_formdata(page, frontend_url):
    requests, errors = open_console(page, frontend_url)
    page.get_by_role('switch', name='隐私保护', exact=True).click()
    page.evaluate('''() => {
      openBindingDialog({accountKey:accountConfigEntries()[0].accountKey});
      const note = document.createElement('span');
      note.id = 'privacyTestNote'; note.textContent = '账号 28881234 持仓 601999.SH';
      note.title = note.textContent; note.setAttribute('aria-label', note.textContent);
      document.body.append(note);
      document.getElementById('statusDetail').textContent = JSON.stringify({account_id:'28881234', balance:1234567.89});
    }''')
    field = page.locator('#bindingAccountId')
    expect(field).to_have_attribute('type', 'password')
    expect(field).to_have_value(ACCOUNT)
    assert page.evaluate("new FormData(document.getElementById('bindingForm')).get('account_id')") == ACCOUNT
    expect(page.locator('#privacyTestNote')).to_have_text('账号 **** 持仓 60****.SH')
    expect(page.locator('#privacyTestNote')).to_have_attribute('title', '账号 **** 持仓 60****.SH')
    expect(page.locator('#privacyTestNote')).to_have_attribute('aria-label', '账号 **** 持仓 60****.SH')
    expect(page.locator('#statusDetail')).to_have_text('***')
    # Editing a protected input keeps the genuine draft, not asterisks.
    field.fill('28889999')
    assert page.evaluate("new FormData(document.getElementById('bindingForm')).get('account_id')") == '28889999'
    page.evaluate('closeBindingDialog()')
    page.get_by_role('switch', name='隐私保护', exact=True).click()
    expect(field).to_have_attribute('type', 'text')
    expect(field).to_have_value('28889999')
    expect(page.locator('#privacyTestNote')).to_have_attribute('title', '账号 28881234 持仓 601999.SH')
    assert json.loads(page.locator('#statusDetail').inner_text())['balance'] == 1234567.89
    assert all(method == 'GET' for method, _ in requests)
    assert not errors


def test_privacy_persists_on_reload_and_syncs_between_tabs(page, frontend_url):
    _, errors = open_console(page, frontend_url)
    page.get_by_role('switch', name='隐私保护', exact=True).click()
    page.reload()
    page.wait_for_function('state.appStarted')
    page.evaluate('hideOnboardingModal({force:true}); closeBindingDialog();')
    seed(page)
    expect(page.get_by_role('switch', name='隐私保护', exact=True)).to_have_attribute('aria-checked', 'true')
    expect(page.locator('#positionsBody td').nth(0)).to_have_text('60****.SH')
    # A fresh rendering is concealed before any animation-frame paint.
    assert page.evaluate('''async () => {
      renderAsset({data:{balance:88887777}});
      await new Promise(requestAnimationFrame);
      return document.querySelector('#assetGrid strong').textContent === '***';
    }''')
    second = page.context.new_page()
    try:
        _, other_errors = open_console(second, frontend_url)
        expect(second.get_by_role('switch', name='隐私保护', exact=True)).to_have_attribute('aria-checked', 'true')
        second.get_by_role('switch', name='隐私保护', exact=True).click()
        expect(page.get_by_role('switch', name='隐私保护', exact=True)).to_have_attribute('aria-checked', 'false')
        expect(page.locator('#positionsBody td').nth(0)).to_have_text(SYMBOL)
        assert not other_errors
    finally:
        second.close()
    assert not errors


def test_orders_trades_logs_and_keyboard_switch_share_privacy_state(page, frontend_url):
    _, errors = open_console(page, frontend_url)
    page.evaluate('''() => {
      log('查询持仓 601999.SH', {account_id:'28881234', position_profit:-432.10}, {category:'account'});
      setView('orders');
    }''')
    toggle = page.get_by_role('switch', name='隐私保护', exact=True)
    toggle.focus()
    page.keyboard.press('Space')
    expect(toggle).to_have_attribute('aria-checked', 'true')
    expect(page.locator('#ordersBody td').nth(4)).to_have_text('60****.SH')
    expect(page.locator('#ordersBody td').nth(6)).to_have_text('***')
    expect(page.locator('#ordersBody td').last).to_have_text('****')
    expect(page.locator('#tradeTradesBody td').nth(3)).to_have_text('***')
    row = page.locator('#ordersBody tr').first
    assert row.get_attribute('data-order-id') == '8100923456'
    assert row.get_attribute('data-code') == SYMBOL
    expect(page.locator('.log-detail pre').first).to_have_text('***')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.keyboard.press('Enter')
    expect(toggle).to_have_attribute('aria-checked', 'false')
    expect(page.locator('#ordersBody td').last).to_have_text('8100923456')
    assert not errors
