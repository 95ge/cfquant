"""教程阅读器与Python接口导航的自动化回归测试。"""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlparse

import pytest

playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect
FRONTEND = Path(__file__).resolve().parents[2] / "web_dashboard"


class StaticHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def frontend_url():
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(StaticHandler, directory=str(FRONTEND))
    )
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield "http://127.0.0.1:%s" % server.server_port
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)


@pytest.fixture(scope="module")
def browser():
    with playwright.sync_playwright() as driver:
        browser = driver.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture(params=[1440, 390], ids=["desktop", "mobile"])
def page(browser, request):
    context = browser.new_context(viewport={"width": request.param, "height": 900})
    page = context.new_page()
    page.set_default_timeout(10000)
    yield page
    context.close()


def open_app(page, frontend_url, setup_required=True, *, legacy_entry=True, account_configs=None):
    requests = []
    errors = []

    def respond(route):
        path = urlparse(route.request.url).path
        requests.append((route.request.method, path))
        data = {}
        if path == "/api/config":
            data = {
                "setup": {"setup_required": setup_required},
                "account_configs": account_configs or {},
                "server_access": {"web_auth_enabled": False},
            }
        route.fulfill(json={"ok": True, "data": data})

    page.on("pageerror", lambda error: errors.append(str(error)))
    page.route("**/api/**", respond)
    page.goto(frontend_url)
    page.wait_for_function("state.appStarted")
    if not account_configs:
        expect(page.locator("#bindingDialogOverlay")).to_be_visible()
    if legacy_entry:
        # These existing tests exercise the manually accessible legacy forms.
        # Fresh-start regressions below use the actual binding entry instead.
        page.evaluate("closeBindingDialog()")
        page.evaluate("showSetupOverlay()" if setup_required else "openOnboardingGuide()")
        expect(page.locator("#setupOverlay" if setup_required else "#onboardingWizard")).to_be_visible()
    return requests, errors


def assert_reader_layout(page):
    measurements = page.locator("#tutorialReader").evaluate("""reader => ({
        width: reader.clientWidth,
        scrollWidth: reader.scrollWidth,
        bodyWidth: document.querySelector('#tutorialReaderBody').clientWidth,
        bodyScrollWidth: document.querySelector('#tutorialReaderBody').scrollWidth,
        focusedInside: reader.contains(document.activeElement)
    })""")
    assert measurements["scrollWidth"] <= measurements["width"]
    assert measurements["bodyScrollWidth"] <= measurements["bodyWidth"]
    assert measurements["focusedInside"]


def test_first_setup_can_read_without_saving_and_preserves_draft(page, frontend_url, tmp_path):
    requests, errors = open_app(page, frontend_url)
    opener = page.locator("#setupOverlay [data-open-tutorial]")
    expect(page.locator("#setupAccountId")).to_have_value("")
    expect(page.locator("#setupQmtDir")).to_have_value("")
    expect(page.locator("#setupMode")).to_have_value("lite")
    assert page.locator('#setupMode option:not([hidden])').evaluate_all('rows => rows.map(row => row.value)') == ['lite']
    page.screenshot(path=str(tmp_path / "setup.png"))
    opener.click()
    expect(page.locator("#tutorialReader")).to_be_visible()
    assert page.evaluate("state.setup.setup_required && state.appStarted")
    page.locator('#tutorialReader [data-guide="python"]').click()
    expect(page.locator("#python-prepare")).to_be_visible()
    expect(page.locator("#tutorialReader .tutorial-menu")).to_be_visible()
    assert page.locator('#tutorialReader .tutorial-menu-item[data-guide="python"]').evaluate(
        "node => node.classList.contains('active')"
    )
    menu_position = page.locator("#tutorialReader .tutorial-layout").evaluate("""layout => {
        const menu = layout.querySelector('.tutorial-menu').getBoundingClientRect();
        const content = layout.querySelector('.tutorial-content').getBoundingClientRect();
        return {
            menuRight: menu.right,
            menuBottom: menu.bottom,
            contentLeft: content.left,
            contentTop: content.top,
        };
    }""")
    if page.viewport_size["width"] > 980:
        assert menu_position["menuRight"] <= menu_position["contentLeft"] + 1
    else:
        assert menu_position["menuBottom"] <= menu_position["contentTop"] + 1
    expect(page.locator('#tutorialReader [data-guide-panel="python"] pre[data-language="python"]')).to_have_count(15)
    page.screenshot(path=str(tmp_path / "tutorial-start.png"))
    page.locator('#tutorialReader a[href="#python-order"]').click()
    top = page.locator("#python-order").evaluate("node => node.getBoundingClientRect().top")
    content_top = page.locator("#tutorialReader .tutorial-content").evaluate("node => node.getBoundingClientRect().top")
    assert top >= content_top
    assert_reader_layout(page)
    page.screenshot(path=str(tmp_path / "tutorial-reader.png"))
    page.keyboard.press("Escape")
    expect(page.locator("#tutorialReader")).not_to_be_visible()
    expect(opener).to_be_focused()

    page.locator("#setupEnableWebAuth").check()
    draft = {
        "setupAdminUsername": "draft-admin",
        "setupAdminPassword": "draft-password",
        "setupAdminPasswordConfirm": "draft-password",
        "setupAccountId": "DRAFT_ACCOUNT",
        "setupQmtDir": r"D:\QMT-DRAFT",
    }
    for field, value in draft.items():
        page.locator("#" + field).fill(value)
    page.locator("#setupAccountType").select_option("CREDIT")
    page.locator("#setupMode").select_option("socket")
    draft["setupQmtTradeDir"] = r"D:\QMT-TRADE-DRAFT"
    page.locator("#setupQmtTradeDir").fill(draft["setupQmtTradeDir"])
    opener.click()
    page.locator('[data-python-back]').click()
    page.locator('#tutorialReader [data-guide="web_console"]').click()
    page.locator("#closeTutorialReaderBtn").click()
    expected_draft = {
        **draft,
        "setupQmtDir": r"D:\QMT-DRAFT\bin.x64",
        "setupQmtTradeDir": r"D:\QMT-TRADE-DRAFT\bin.x64",
    }
    for field, value in expected_draft.items():
        expect(page.locator("#" + field)).to_have_value(value)
    expect(page.locator("#setupAccountType")).to_have_value("CREDIT")
    expect(page.locator("#setupMode")).to_have_value("socket")
    expect(page.locator(".view-tutorial > .tutorial-layout")).to_have_count(1)
    assert all(method == "GET" for method, path in requests)
    assert errors == []


@pytest.mark.parametrize("saved_mode,saved_topic", [(None, "latency"), ("ctypes", "quickstart"), ("advanced", "deploy")])
def test_current_deployment_and_saved_tab_navigation_before_setup(page, frontend_url, saved_mode, saved_topic):
    page.add_init_script("localStorage.setItem('cfquant.tutorial_topic', '%s')" % saved_topic)
    if saved_mode:
        page.add_init_script("localStorage.setItem('cfquant.deploy_mode_tab', '%s')" % saved_mode)
    requests, errors = open_app(page, frontend_url)
    page.locator("#setupOverlay [data-open-tutorial]").click()
    expect(page.locator('#tutorialReader .tutorial-menu-item.active')).to_have_attribute('data-guide', 'deploy')
    expect(page.locator('#tutorialReader .tutorial-menu-item')).to_have_count(14)
    for removed in ("latency", "quickstart"):
        expect(page.locator('[data-guide="%s"], [data-guide-panel="%s"]' % (removed, removed))).to_have_count(0)
    expect(page.locator('#tutorialReader [data-guide="api"] strong')).to_have_text('HTTP / WebSocket')
    page.locator('#tutorialReader [data-guide="deploy"]').click()
    initial_mode = "advanced" if saved_mode == "advanced" else "lite"
    expect(page.locator('[data-deploy-mode-panel="%s"]' % initial_mode)).to_be_visible()
    expect(page.locator('[data-deploy-mode="ctypes"]')).to_have_count(0)
    for mode in ("lite", "advanced"):
        page.locator('#tutorialReader [data-deploy-mode="%s"]' % mode).click()
        expect(page.locator('[data-deploy-mode-panel="%s"]' % mode)).to_be_visible()
    expect(page.locator('#deployModePanelAdvanced')).to_contain_text('配置哪个 QMT')
    expect(page.locator('#deployModePanelAdvanced')).to_contain_text('分别处理启动和登录')
    panel = page.locator('#tutorialReader [data-guide-panel="deploy"]')
    expect(panel).to_contain_text('保存并重启 QMT')
    expect(panel.locator('.guide-image-card')).to_have_count(0)
    assert '通用模式' not in panel.inner_text()
    assert_reader_layout(page)
    page.locator('#tutorialReader [data-guide="bridge"]').click()
    expect(page.locator('[data-guide-panel="bridge"]')).to_contain_text('由目标中心解析绑定')
    page.locator('#tutorialReader [data-guide="onboarding"]').click()
    expect(page.locator("#tutorialReader")).not_to_be_visible()
    expect(page.locator("#setupOverlay")).to_be_visible()
    assert page.locator("#imageLightbox").evaluate("node => node.parentElement === document.body")
    assert all(method == "GET" for method, path in requests)
    assert errors == []


def test_onboarding_draft_and_locked_bridge_flow_survive_reading(page, frontend_url):
    requests, errors = open_app(page, frontend_url, setup_required=False)
    page.locator("#onboardingStartConfigBtn").click()
    expect(page.locator("#onboardingMode")).to_have_value("lite")
    assert page.locator('#onboardingMode option:not([hidden])').evaluate_all('rows => rows.map(row => row.value)') == ['lite']
    page.locator("#onboardingAccountId").fill("DRAFT_ACCOUNT")
    page.locator("#onboardingAccountType").select_option("CREDIT")
    page.locator("#onboardingMode").select_option("socket")
    page.locator("#onboardingQmtDir").fill(r"D:\DRAFT-QMT")
    page.locator("#onboardingQmtTradeDir").fill(r"D:\DRAFT-TRADE")
    page.locator("#onboardingDataProvider").uncheck()
    snapshot = page.evaluate("({values: onboardingValues(), step: state.onboardingStep, done: [...state.onboardingDoneSteps]})")
    opener = page.locator("#onboardingWizard [data-open-tutorial]")
    opener.click()
    page.locator('#tutorialReader [data-guide="python"]').click()
    page.locator("#closeTutorialReaderBtn").click()
    assert page.evaluate("({values: onboardingValues(), step: state.onboardingStep, done: [...state.onboardingDoneSteps]})") == snapshot
    expect(page.locator("#onboardingWizard")).to_be_visible()

    page.evaluate("beginOnboardingRestartFlow(onboardingValues(), {context: 'onboarding', returnTarget: 'deploy'})")
    page.locator("#onboardingRefreshBridgeBtn").click()
    page.wait_for_function("state.onboardingBridgeCheckInFlight")
    token = page.evaluate("state.onboardingBridgeCheckToken")
    opener.click()
    page.locator('[data-python-back]').click()
    page.locator('#tutorialReader [data-guide="troubleshooting"]').click()
    assert_reader_layout(page)
    page.keyboard.press("Escape")
    expect(page.locator("#onboardingWizard")).to_be_visible()
    assert page.evaluate("state.onboardingBindingFlowActive && state.onboardingBridgeCheckInFlight")
    assert page.evaluate("state.onboardingBridgeCheckToken") == token
    assert page.evaluate("state.onboardingStep") == "bridge"
    expect(page.locator("#closeOnboardingBtn")).to_be_disabled()
    page.keyboard.press("Escape")
    expect(page.locator("#onboardingWizard")).to_be_visible()
    assert not any(path == "/api/setup/initialize" or path == "/api/order" for method, path in requests)
    assert errors == []


def python_directory(page):
    menu = page.locator('[data-python-menu]')
    if menu.is_visible() and menu.get_attribute('aria-expanded') != 'true':
        menu.click()


def test_python_api_search_status_examples_and_deep_links(page, frontend_url, tmp_path):
    page.add_init_script("Object.defineProperty(navigator, 'clipboard', {value: {writeText: async text => { window.copiedText = text; }}})")
    requests, errors = open_app(page, frontend_url)
    remote_requests = []
    page.route('https://dict.thinktrader.net/**', lambda route: (remote_requests.append(route.request.url), route.fulfill(body='<html><body>Official reference fixture</body></html>', content_type='text/html')))
    page.locator('#setupOverlay [data-open-tutorial]').click()
    page.locator('#tutorialReader [data-guide="python"]').click()
    python_directory(page)
    group_toggle = page.locator('[data-python-groups-toggle]')
    group_count = page.locator('.python-nav-group').count()
    assert group_count > 0
    expect(group_toggle).to_have_text('全部展开')
    expect(page.locator('.python-nav-group[open]')).to_have_count(0)
    group_toggle.click()
    expect(group_toggle).to_have_text('全部收起')
    expect(page.locator('.python-nav-group[open]')).to_have_count(group_count)
    group_toggle.click()
    expect(group_toggle).to_have_text('全部展开')
    expect(page.locator('.python-nav-group[open]')).to_have_count(0)
    group_toggle.click()
    expect(group_toggle).to_have_text('全部收起')
    expect(page.locator('.python-nav-group[open]')).to_have_count(group_count)
    page.locator('#pythonApiSearch').fill('get_financial_data')
    expect(page.locator('.python-api-nav [data-python-entry^="xtdata."]')).to_have_count(1)
    page.locator('.python-api-nav [data-python-entry="xtdata.get_financial_data"]').click()
    expect(page.locator('.python-document-head h2')).to_have_text('get_financial_data')
    expect(page.locator('.python-solution .python-status')).to_have_text('部分适配')
    expect(page.locator('.python-solution')).to_contain_text('field_list')
    assert_reader_layout(page)
    pane = page.locator('.python-reading-pane')
    assert pane.evaluate('node => node.scrollWidth <= node.clientWidth')
    page.screenshot(path=str(tmp_path / 'python-api-reference.png'))
    page.locator('.python-solution [data-python-copy]').last.click()
    assert 'field_list=["ASHAREBALANCESHEET.fix_assets"]' in page.evaluate('window.copiedText')
    assert not remote_requests
    page.locator('.python-original summary').click()
    expect(page.frame_locator('.python-original iframe').locator('body')).to_contain_text('Official reference fixture')
    assert len(remote_requests) == 1
    assert remote_requests[0].startswith('https://dict.thinktrader.net/nativeApi/xtdata.html')
    page.locator('.python-original summary').click()
    page.locator('[data-python-link]').click()
    deep_link = page.evaluate('window.copiedText')
    assert deep_link.endswith('#python-api=xtdata.get_financial_data')

    python_directory(page)
    page.locator('#pythonApiSearch').fill('generate_index_data')
    page.locator('#pythonApiFilter').select_option('unavailable')
    page.locator('.python-api-nav [data-python-entry="xtdata.generate_index_data"]').click()
    expect(page.locator('.python-solution')).to_contain_text('尚未支持')
    expect(page.locator('.python-solution pre')).to_have_count(0)
    page.screenshot(path=str(tmp_path / 'python-api-unsupported.png'))
    page.go_back()
    expect(page.locator('.python-document-head h2')).to_have_text('get_financial_data')

    python_directory(page)
    page.locator('#pythonApiSearch').fill('no_such_interface_123')
    expect(page.locator('[data-python-reset]')).to_be_visible()
    page.locator('[data-python-reset]').click()
    expect(page.locator('#pythonApiSearch')).to_have_value('')
    page.locator('.python-api-nav [data-python-entry="xtdata.subscribe_formula"]').click()
    expect(page.locator('.python-solution .python-status')).to_contain_text('条件待验证')
    expect(page.locator('.python-solution pre')).to_have_count(0)
    page.goto(deep_link)
    page.reload()
    page.evaluate("closeBindingDialog(); showSetupOverlay()")
    page.locator('#setupOverlay [data-open-tutorial]').click()
    expect(page.locator('.python-document-head h2')).to_have_text('get_financial_data')
    assert all(method == 'GET' for method, path in requests)
    assert errors == []


def test_every_python_reference_entry_renders_without_live_backend(page, frontend_url):
    requests, errors = open_app(page, frontend_url)
    page.locator('#setupOverlay [data-open-tutorial]').click()
    page.locator('#tutorialReader [data-guide="python"]').click()
    failures = page.evaluate("""() => {
        const failures = [];
        for (const entry of [...CFQUANT_PYTHON_API.entries, ...CFQUANT_PYTHON_API.references]) {
            const button = [...document.querySelectorAll('.python-api-nav [data-python-entry]')].find(node => node.dataset.pythonEntry === entry.id);
            if (!button) { failures.push(entry.id + ': missing navigation'); continue; }
            button.click();
            if (document.querySelector('.python-document-head h2').textContent !== entry.name) failures.push(entry.id + ': missing document');
            if (entry.example && !document.querySelector('.python-solution pre').textContent) failures.push(entry.id + ': missing solution');
            const pane = document.querySelector('.python-reading-pane');
            if (pane.scrollWidth > pane.clientWidth) failures.push(entry.id + ': horizontal overflow');
        }
        return failures;
    }""")
    assert failures == []
    page.locator('[data-python-back]').click()
    expect(page.locator('#tutorialReader [data-guide="python"]')).to_be_visible()
    page.locator('#closeTutorialReaderBtn').click()
    assert all(method == 'GET' for method, path in requests)
    assert errors == []
