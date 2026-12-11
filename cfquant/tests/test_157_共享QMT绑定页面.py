"""新增共享终端账号时复用登录，并通过一次保存请求重启。"""

import pytest

from cfquant.tests.test_133_教程阅读器与Python接口导航 import browser, page, frontend_url, open_app, expect


@pytest.mark.parametrize('action', ['save', 'cancel'])
def test_shared_terminal_binding(page, frontend_url, action):
    original = dict(account_key='stock:STOCK:10001', bridge_id='stock', account_id='10001',
        account_type='STOCK', display_name='原普通账号', qmt_dir='C:/SharedQMT/bin.x64', enabled=True,
        mode='lite', qmt_strategy={'enabled': True, 'autorun': True},
        qmt_auto_login=dict(enabled=True, auto_fill_credentials=True, login_account='fixture-login',
                            password_saved=True, restart_times=['09:00']),
        qmt_vm={'disable_vm': False, 'inject_mac': False})
    requests, errors = open_app(page, frontend_url, setup_required=False, legacy_entry=False,
                               account_configs={original['account_key']: original})
    saved = []
    def processes(route):
        route.fulfill(json={'ok': True, 'data': {
            'qmt_dir': original['qmt_dir'], 'running': True, 'pids': [123],
            'affected_accounts': [original],
        }})
    def save(route):
        body = route.request.post_data_json
        saved.append(body)
        row = dict(body, account_key='credit:CREDIT:10001', bridge_id='credit',
                   qmt_auto_login=original['qmt_auto_login'])
        route.fulfill(json={'ok': True, 'data': {
            'account': row, 'account_configs': {original['account_key']: original, row['account_key']: row},
            'account_pairs': {}, 'qmt_strategy_deploy': {'enabled': True, 'targets': []},
            'qmt_auto_login': original['qmt_auto_login'],
        }})
    page.route('**/api/qmt/processes?*', processes)
    page.route('**/api/account-config', save)
    page.evaluate('openBindingDialog()')
    page.locator('#bindingAccountId').fill('10001')
    page.locator('#bindingDisplayName').fill('共享终端信用账户')
    page.locator('#bindingAccountType').select_option('CREDIT')
    page.locator('#bindingQmtDir').fill('C:/SharedQMT/python')
    page.wait_for_function("document.querySelector('#bindingQmtLoginPassword').dataset.saved === 'true'")
    assert page.locator('#bindingQmtLoginAccount').input_value() == 'fixture-login'
    page.locator('#bindingForm [type="submit"]').click()
    expect(page.locator('#bindingQmtProcessOverlay')).to_be_visible()
    expect(page.locator('#bindingQmtProcessPromptStatus')).to_contain_text('原普通账号')
    if action == 'cancel':
        page.locator('#bindingQmtProcessCancelBtn').click()
        expect(page.locator('#bindingQmtProcessOverlay')).not_to_be_visible()
        assert saved == []
    else:
        page.locator('#bindingQmtProcessStopContinueBtn').click()
        expect(page.locator('#bindingDialogOverlay')).not_to_be_visible()
        assert len(saved) == 1 and saved[0]['auto_close_qmt'] is True
        assert saved[0]['account_type'] == 'CREDIT'
        assert saved[0]['qmt_auto_login']['login_account'] == 'fixture-login'
        assert 'password' not in saved[0]['qmt_auto_login']
    assert not any(path in ('/api/qmt/processes/stop', '/api/qmt/processes/start') for _, path in requests)
    assert errors == []
