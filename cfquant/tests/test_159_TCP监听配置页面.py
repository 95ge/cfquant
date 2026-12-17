"""Browser verification of TCP settings and actual restart acknowledgement."""
from cfquant.tests.test_133_教程阅读器与Python接口导航 import browser, page, frontend_url, open_app, expect


def open_tcp(page, frontend_url):
    _, errors = open_app(page, frontend_url, setup_required=False, legacy_entry=False)
    settings = dict(configured=dict(bind_host='0.0.0.0', port=2049),
                    current=dict(bind_host='0.0.0.0', port=2049, connect_host='127.0.0.1', running=True))
    page.route('**/api/tcp-listener', lambda route: route.fulfill(json={'ok': True, 'data': settings}))
    page.evaluate("closeBindingDialog(); setView('settings'); setSettingsTab('tcp-listener')")
    expect(page.locator('#saveTcpListenerBtn')).to_be_enabled()
    assert page.locator('#tcpListenerForm').evaluate('el => el.scrollWidth <= el.clientWidth')
    return settings, errors


def test_settings_save_waits_for_new_center_and_matching_listener(page, frontend_url):
    settings, errors = open_tcp(page, frontend_url)
    sent, probes = [], []
    def save(route):
        if route.request.method == 'GET':
            return route.fulfill(json={'ok': True, 'data': settings})
        sent.append(route.request.post_data_json)
        settings['configured'] = dict(bind_host='127.0.0.1', port=2149)
        settings['current'].update(bind_host='127.0.0.1', port=2149)
        route.fulfill(json={'ok': True, 'data': {'reload': dict(restart_scope='center', previous_boot_id='old',
            previous_center_pid=10, expected_tcp_listener=dict(bind_host='127.0.0.1', port=2149))}})
    page.route('**/api/tcp-listener', save)
    def health(route):
        probes.append(True)
        # First the old A, then a new A with the wrong port, finally the requested listener.
        n = len(probes)
        route.fulfill(json={'ok': True, 'data': dict(status='ok', ready=True,
            boot_id='old' if n == 1 else 'new', center_pid=10 if n == 1 else 11,
            tcp_listener=dict(bind_host='127.0.0.1', port=2049 if n < 3 else 2149, connected=True))})
    page.route('**/api/health*', health)
    page.locator('#tcpBindHostInput').fill('127.0.0.1')
    page.locator('#tcpListenPortInput').fill('2149')
    page.locator('#saveTcpListenerBtn').click()
    expect(page.locator('#saveTcpListenerBtn')).to_be_disabled()
    expect(page.locator('#tcpListenerStatus')).to_contain_text('新的 TCP 监听设置已生效', timeout=15000)
    assert sent == [dict(bind_host='127.0.0.1', port=2149)] and len(probes) >= 3
    expect(page.locator('#tcpBoundAddress')).to_have_text('127.0.0.1:2149')
    assert errors == []


def test_failed_save_keeps_form_editable_and_does_not_claim_success(page, frontend_url):
    _, errors = open_tcp(page, frontend_url)
    page.route('**/api/tcp-listener', lambda route: route.fulfill(status=400,
               json={'ok': False, 'error': 'TCP 端口已被占用'}))
    page.locator('#saveTcpListenerBtn').click()
    expect(page.locator('#tcpListenerStatus')).to_contain_text('TCP 端口已被占用')
    expect(page.locator('#saveTcpListenerBtn')).to_be_enabled()
    expect(page.locator('#tcpBindHostInput')).to_be_enabled()
    assert errors == []


def test_restart_timeout_is_not_success(page, frontend_url):
    _, errors = open_tcp(page, frontend_url)
    page.route('**/api/tcp-listener', lambda route: route.fulfill(json={'ok': True, 'data': {'reload': dict(
        restart_scope='center', previous_boot_id='old', previous_center_pid=10,
        expected_tcp_listener=dict(bind_host='0.0.0.0', port=2049))}}))
    page.route('**/api/health*', lambda route: route.fulfill(json={'ok': True, 'data': dict(
        status='ok', ready=True, boot_id='old', center_pid=10)}))
    page.evaluate('saveTcpListener({timeoutMs:1000, initialDelayMs:0, pollIntervalMs:100})')
    expect(page.locator('#tcpListenerStatus')).to_contain_text('A 重启未确认')
    expect(page.locator('#saveTcpListenerBtn')).to_be_enabled()
    assert errors == []
