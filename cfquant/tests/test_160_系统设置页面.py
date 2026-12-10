"""系统设置导航迁移、表单提交与响应式布局的浏览器回归。"""
import json
from urllib.parse import urlparse

import pytest

from cfquant.tests.test_133_教程阅读器与Python接口导航 import browser, expect, frontend_url, open_app, page


def open_settings(page, frontend_url, saved_tab=None):
    if saved_tab is not None:
        page.add_init_script("localStorage.setItem('cfquant.settings_tab', %s)" % json.dumps(saved_tab))
    requests, errors = open_app(page, frontend_url, setup_required=False, legacy_entry=False)
    page.route('**/api/tcp-listener', lambda route: route.fulfill(json={'ok': True, 'data': {
        'configured': {'bind_host': '0.0.0.0', 'port': 2049},
        'current': {'bind_host': '0.0.0.0', 'port': 2049, 'connect_host': '127.0.0.1', 'running': True}}}))
    page.route('**/api/access-keys', lambda route: route.fulfill(json={'ok': True, 'data': {'items': [], 'accounts': []}}))
    page.route('**/api/access-keys/audit?*', lambda route: route.fulfill(json={'ok': True, 'data': {'items': [], 'total': 0}}))
    page.evaluate("closeBindingDialog(); setView('settings')")
    return requests, errors


def select_category(page, name):
    if page.locator('#settingsCategorySelect').is_visible():
        page.locator('#settingsCategorySelect').select_option(name)
    else:
        button = page.locator('.settings-menu-item[data-settings-tab="%s"]' % name)
        button.focus()
        page.keyboard.press('Enter')
    expect(page.locator('.settings-section:not([hidden])')).to_have_count(1)
    expect(page.locator('.settings-section.active')).to_have_attribute('data-settings-tab', name)


@pytest.mark.parametrize('saved, expected', [(None, 'tcp-listener'), ('transport', 'tcp-listener'),
                                           ('qmt-log', 'log-cleanup'), ('invalid"]', 'tcp-listener')])
def test_old_navigation_is_migrated_without_writes(page, frontend_url, saved, expected):
    requests, errors = open_settings(page, frontend_url, saved)
    expect(page.locator('.settings-section.active')).to_have_attribute('data-settings-tab', expected)
    assert page.evaluate("localStorage.getItem('cfquant.settings_tab')") == expected
    expect(page.locator('#settingsCategorySelect')).to_have_value(expected)
    expect(page.locator('#transportModeSelect, #transportModeSelect2, #startPipeHubBtn, #stopPipeHubBtn')).to_have_count(0)
    assert all(method == 'GET' for method, _ in requests)
    assert errors == []


def test_navigation_resizes_without_losing_draft_or_overflow(page, frontend_url):
    _, errors = open_settings(page, frontend_url)
    select_category(page, 'web-access')
    page.locator('#webPortInput').fill('8877')
    # Traverse desktop, tablet and phone layouts with the same unsaved form.
    for width in (1440, 1024, 768, 390):
        page.set_viewport_size({'width': width, 'height': 900})
        for name in ('tcp-listener', 'api-key', 'remote-management', 'update', 'log-cleanup',
                     'python-environment', 'system-info', 'profile', 'web-access'):
            select_category(page, name)
            assert page.locator('.settings-section.active').evaluate('el => el.scrollWidth <= el.clientWidth')
            assert page.locator('.settings-panel').evaluate('el => el.scrollWidth <= el.clientWidth')
        expect(page.locator('#webPortInput')).to_have_value('8877')
    expect(page.locator('.toolbar')).not_to_be_visible()
    assert errors == []


def test_web_form_keeps_login_and_address_in_one_save(page, frontend_url):
    _, errors = open_settings(page, frontend_url)
    sent = []

    def save(route):
        body = route.request.post_data_json
        sent.append(body)
        route.fulfill(json={'ok': True, 'data': {**body, 'allowed_domains': body['allowed_domains'].split(','),
                                               'reload': None, 'requires_restart': True}})

    page.route('**/api/server-access', save)
    select_category(page, 'web-access')
    page.locator('#webPortInput').fill('8877')
    page.locator('#allowApiRemoteAccess').check()
    page.locator('#webAllowedDomainsInput').fill('console.example.com')
    page.locator('#webAuthEnabledInput').check()
    page.locator('#webAuthUsernameInput').fill('test-admin')
    page.locator('#webAuthPasswordInput').fill('test-password-only')
    page.locator('#apiBaseUrlInput').fill('http://console.example.com:8877')
    page.locator('#saveApiServerBtn').click()
    expect(page.locator('#apiServerStatus')).to_contain_text('已保存')
    assert sent == [{'allow_remote': True, 'api_base_url': 'http://console.example.com:8877',
                     'web_port': 8877, 'allowed_domains': 'console.example.com', 'web_auth_enabled': True,
                     'web_auth_username': 'test-admin', 'web_auth_password': 'test-password-only', 'reload': False}]
    expect(page.locator('#webAuthPasswordInput')).to_have_value('')
    expect(page.locator('#saveApiServerBtn')).to_be_enabled()
    assert errors == []


def test_merged_logs_submit_independently_and_read_history(page, frontend_url):
    _, errors = open_settings(page, frontend_url)
    sent = []

    def save(route):
        sent.append((urlparse(route.request.url).path, route.request.post_data_json))
        route.fulfill(json={'ok': True, 'data': route.request.post_data_json})

    page.route('**/api/qmt-log-language', save)
    page.route('**/api/log-cleanup', save)
    page.route('**/api/log-files?*', lambda route: route.fulfill(json={'ok': True, 'data': {
        'files': [{'name': 'test.log', 'size': 1024}]}}))
    page.route('**/api/log-file?*', lambda route: route.fulfill(json={'ok': True, 'data': {
        'text': 'Test log contents', 'truncated': False}}))
    select_category(page, 'log-cleanup')
    page.locator('#qmtLogEnabled').uncheck()
    page.locator('#qmtLogLanguageSelect').select_option('en')
    page.locator('#saveQmtLogLanguageBtn').click()
    expect(page.locator('#qmtLogLanguageStatus')).to_contain_text('日志关闭')
    page.locator('#logRetentionDays').fill('14')
    page.locator('#cleanupQmtUserdataLogs').check()
    page.locator('#saveLogCleanupBtn').click()
    expect(page.locator('#logCleanupStatus')).to_contain_text('14')
    assert sent == [('/api/qmt-log-language', {'language': 'en', 'enabled': False}),
                    ('/api/log-cleanup', {'qmt_userdata_log_cleanup_enabled': True, 'retention_days': 14})]
    page.locator('#logFilesForm button[type="submit"]').click()
    expect(page.locator('#logFileStatus')).to_contain_text('1 个文件')
    page.locator('#logFileSelect').select_option('test.log')
    page.locator('#readLogFileBtn').click()
    expect(page.locator('#logFileContent')).to_have_text('Test log contents')
    assert errors == []


def test_key_record_action_opens_audit_and_sdk_install_fields_toggle(page, frontend_url):
    _, errors = open_settings(page, frontend_url)
    page.route('**/api/access-keys', lambda route: route.fulfill(json={'ok': True, 'data': {'accounts': [], 'items': [{
        'id': 'test-key', 'name': '测试客户端', 'masked': 'test-***', 'all_accounts': True,
        'permissions': ['query'], 'enabled': True, 'limits': {'requests_per_minute': 60,
        'requests_per_second': 5, 'trades_per_minute': 10}}]}}))
    select_category(page, 'api-key')
    expect(page.locator('#accessAuditKeyFilter')).not_to_be_visible()
    page.locator('[data-access-key-action="audit"]').click()
    expect(page.locator('#accessAuditKeyFilter')).to_be_visible()
    expect(page.locator('#accessAuditKeyFilter')).to_have_value('test-key')
    expect(page.locator('#accessAuditKeyFilter')).to_be_focused()
    select_category(page, 'python-environment')
    expect(page.locator('#settingsPythonExecutable')).not_to_be_visible()
    page.locator('#settingsPythonEnvironmentMode').select_option('custom')
    expect(page.locator('#settingsPythonExecutable')).to_be_visible()
    expect(page.locator('#savePythonEnvironmentBtn')).to_have_text('保存并安装 SDK')
    page.locator('#settingsPythonEnvironmentMode').select_option('default')
    expect(page.locator('#settingsPythonExecutable')).to_be_disabled()
    expect(page.locator('#settingsPythonExecutable').locator('..')).not_to_be_visible()
    assert errors == []


def test_saved_sdk_target_loads_on_start_and_submits_as_install_target(page, frontend_url):
    _, errors = open_settings(page, frontend_url)
    saved = {'mode': 'custom', 'configured_executable': r'D:\StrategyPython\python.exe'}
    page.route('**/api/config', lambda route: route.fulfill(json={'ok': True, 'data': {
        'setup': {'setup_required': False}, 'account_configs': {},
        'server_access': {'web_auth_enabled': False}, 'python_environment': saved}}))
    sent = []

    def install(route):
        sent.append(route.request.post_data_json)
        route.fulfill(json={'ok': True, 'data': {'python_environment': saved}})

    page.route('**/api/python-environment', install)
    page.reload()
    page.wait_for_function('state.appStarted')
    page.evaluate("closeBindingDialog(); setView('settings')")
    select_category(page, 'python-environment')
    expect(page.locator('#settingsPythonEnvironmentMode')).to_have_value('custom')
    expect(page.locator('#settingsPythonExecutable')).to_have_value(saved['configured_executable'])
    page.locator('#savePythonEnvironmentBtn').click()
    expect(page.locator('#pythonEnvironmentStatus')).to_contain_text('SDK 已安装')
    assert sent == [{'python_environment': {'mode': 'custom', 'python_executable': saved['configured_executable']}}]
    assert errors == []
