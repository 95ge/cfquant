"""The unified form keeps required setup together and detects runtime preference."""
from pathlib import Path
import pytest

from cfquant.tests.test_133_教程阅读器与Python接口导航 import browser, page, frontend_url, open_app, expect
from cfquant.tests.test_143_绑定Python运行环境页面 import runtime_status


@pytest.mark.parametrize('editing', [False, True])
def test_account_credentials_and_environment_share_one_page(page, frontend_url, editing):
    row = dict(account_key='fixture', account_id='fixture-fund', display_name='测试账户',
               qmt_dir='D:/QMT-FAKE', mode='lite', qmt_auto_login=dict(
                   enabled=True, login_account='fixture-login', password_saved=True))
    requests, errors = open_app(page, frontend_url, legacy_entry=False,
        account_configs={'fixture': row} if editing else None)
    if editing:
        page.evaluate("openBindingDialog({accountKey: 'fixture'})")
    ids = ['bindingAccountId', 'bindingDisplayName', 'bindingQmtDir', 'bindingMode',
           'bindingQmtLoginAccount', 'bindingQmtLoginPassword', 'bindingStrategyRunMode', 'bindingPythonRuntimePanel']
    for identity in ids:
        expect(page.locator('#' + identity)).to_be_visible()
        assert page.locator('#' + identity).evaluate("el => el.closest('.binding-page').id") == 'bindingPage-account'
    expect(page.locator('#bindingNavigation > button')).to_have_text('账号与环境')
    expect(page.locator('#bindingMode option[value=lite_advanced]')).to_contain_text('不推荐')
    expect(page.locator('#bindingStrategyEnabled')).to_be_checked()
    expect(page.locator('#bindingStrategyEnabled')).not_to_be_visible()
    expect(page.locator('#bindingStrategyStock')).not_to_be_visible()
    expect(page.locator('#bindingQmtDir')).to_have_attribute('required', '')
    expect(page.locator('#bindingAutomationSummary')).to_contain_text('自动导入并管理策略')
    if not editing:
        for suffix in ['QmtAutoLogin', 'QmtAutoFillCredentials', 'StrategyAutorun']:
            expect(page.locator('#binding' + suffix)).to_be_checked()
        expect(page.locator('#bindingAutomationSummary')).to_contain_text('09:00')
    else:
        expect(page.locator('#bindingQmtLoginPassword')).to_have_value('')
        expect(page.locator('#bindingQmtLoginPassword')).not_to_have_attribute('required', '')
    page.locator('#bindingNavigation summary').click()
    page.locator('[data-binding-page=runtime]').click()
    expect(page.locator('#bindingQmtTimerInterval')).to_be_visible()
    page.locator('[data-binding-page=account]').click()
    assert page.locator('#bindingDialogOverlay .binding-dialog').evaluate('el => el.scrollWidth <= el.clientWidth')
    folder = Path(__file__).resolve().parents[2] / 'runtime/screenshots'
    folder.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(folder / ('binding-unified-%s.png' % page.viewport_size['width'])))
    assert not any(method == 'POST' for method, _ in requests)
    assert not errors


@pytest.mark.parametrize('supported,installed312,installed36,expected', [
    (True, True, True, 'py312'), (True, False, True, 'py36'),
    (True, False, False, 'py312'), (False, True, True, 'py36'),
])
def test_auto_runtime_priority_and_no_lifecycle_side_effects(page, frontend_url, supported, installed312, installed36, expected):
    requests, errors = open_app(page, frontend_url, legacy_entry=False)
    status = runtime_status(supported=supported, py312_installed=installed312, config_exists=installed36)
    page.route('**/api/qmt/python-runtime?*', lambda route: route.fulfill(json={'ok': True, 'data': status}))
    page.locator('#bindingAccountId').fill('fixture-fund')
    page.locator('#bindingQmtDir').fill('D:/QMT-FAKE')
    page.wait_for_function('state.bindingPythonRuntime && !state.bindingPythonRuntimeChecking')
    expect(page.locator('#bindingPythonRuntimeSelect')).to_have_value(expected)
    if supported:
        page.locator('#bindingPythonRuntimeSelect').select_option('py36')
        page.locator('#bindingPythonRuntimeRefreshBtn').click()
        page.wait_for_function('!state.bindingPythonRuntimeChecking')
        expect(page.locator('#bindingPythonRuntimeSelect')).to_have_value('py36')
    assert not any(method == 'POST' for method, _ in requests)
    assert not errors


def test_save_unified_form_posts_credentials_and_automation_together(page, frontend_url):
    _, errors = open_app(page, frontend_url, legacy_entry=False)
    saved = []
    def save(route):
        body = route.request.post_data_json
        saved.append(body)
        account = dict(body, account_key='fixture', bridge_id='test')
        account['qmt_auto_login'] = dict(body['qmt_auto_login'], password_saved=True)
        account['qmt_auto_login'].pop('password', None)
        route.fulfill(json={'ok': True, 'data': {'account': account, 'account_configs': {'fixture': account},
            'account_pairs': {}, 'bridges': {}, 'qmt_strategy_deploy': {'enabled': True}}})
    page.route('**/api/account-config', save)
    for identity, value in dict(bindingDisplayName='测试账户', bindingAccountId='fixture-fund',
            bindingQmtDir='D:/QMT-FAKE', bindingQmtLoginAccount='fixture-login',
            bindingQmtLoginPassword='synthetic-test-password').items():
        page.locator('#' + identity).fill(value)
    page.locator('#bindingForm [type=submit]').click()
    expect(page.locator('#bindingDialogOverlay')).not_to_be_visible()
    assert len(saved) == 1
    body = saved[0]
    assert body['mode'] == 'lite' and body['qmt_strategy']['enabled'] and body['qmt_strategy']['autorun']
    assert body['qmt_strategy']['stock'] == 'SH000300'
    assert body['qmt_auto_login']['enabled'] and body['qmt_auto_login']['auto_fill_credentials']
    assert body['qmt_auto_login']['restart_times'] == ['09:00']
    assert body['qmt_auto_login']['login_account'] == 'fixture-login'
    assert body['qmt_auto_login']['password'] == 'synthetic-test-password'
    assert not errors


def test_auto_choice_tracks_newly_available_runtime_until_manually_changed(page, frontend_url):
    _, errors = open_app(page, frontend_url, legacy_entry=False)
    status = runtime_status(py312_installed=False)
    page.route('**/api/qmt/python-runtime?*', lambda route: route.fulfill(json={'ok': True, 'data': status}))
    page.locator('#bindingAccountId').fill('fixture-fund')
    page.locator('#bindingQmtDir').fill('D:/QMT-FAKE')
    page.wait_for_function('state.bindingPythonRuntime && !state.bindingPythonRuntimeChecking')
    expect(page.locator('#bindingPythonRuntimeSelect')).to_have_value('py36')
    status['binding']['runtimes']['py312']['installed'] = True
    page.locator('#bindingPythonRuntimeRefreshBtn').click()
    expect(page.locator('#bindingPythonRuntimeSelect')).to_have_value('py312')
    page.locator('#bindingPythonRuntimeSelect').select_option('py36')
    page.locator('#bindingPythonRuntimeRefreshBtn').click()
    page.wait_for_function('!state.bindingPythonRuntimeChecking')
    expect(page.locator('#bindingPythonRuntimeSelect')).to_have_value('py36')
    assert not errors


def test_old_draft_restores_runtime_choice_and_enables_required_strategy_management(page, frontend_url):
    _, errors = open_app(page, frontend_url, legacy_entry=False)
    status = runtime_status(py312_installed=True)
    page.route('**/api/qmt/python-runtime?*', lambda route: route.fulfill(json={'ok': True, 'data': status}))
    stored = {}
    def draft(route):
        body = route.request.post_data_json
        if body['action'] == 'save':
            stored.update(body['draft'])
            stored['fields']['bindingStrategyEnabled']['checked'] = False
            stored['fields']['bindingStrategyStock']['value'] = ''
            stored['page'] = 'environment'
            data = {'draft_id': body['draft_id'], 'saved_at': 1}
        else:
            data = {'draft': stored}
        route.fulfill(json={'ok': True, 'data': data})
    page.route('**/api/account-config/draft', draft)
    page.locator('#bindingAccountId').fill('fixture-fund')
    page.locator('#bindingQmtDir').fill('D:/QMT-FAKE')
    page.wait_for_function('state.bindingPythonRuntime && !state.bindingPythonRuntimeChecking')
    page.locator('#bindingPythonRuntimeSelect').select_option('py36')
    page.locator('#saveBindingDraftBtn').click()
    expect(page.locator('#bindingSaveStatus')).to_contain_text('已暂存到本机')
    page.reload()
    page.wait_for_function('state.appStarted')
    page.locator('#restoreBindingDraftBtn').click()
    expect(page.locator('#bindingSaveStatus')).to_contain_text('已恢复草稿')
    page.wait_for_function('state.bindingPythonRuntime && !state.bindingPythonRuntimeChecking')
    expect(page.locator('#bindingPythonRuntimeSelect')).to_have_value('py36')
    expect(page.locator('#bindingStrategyEnabled')).to_be_checked()
    expect(page.locator('#bindingStrategyRunMode')).to_be_enabled()
    assert page.evaluate("readQmtStrategySettings('binding').stock") == 'SH000300'
    expect(page.locator('#bindingAutomationSummary')).to_contain_text('自动导入并管理策略')
    assert not errors
