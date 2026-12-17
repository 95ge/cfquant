from cfquant.tests.test_138_网页导航与显示偏好 import browser, page, expect, frontend_url, open_console


def test_boot_start_switch(page, frontend_url):
    requests, errors = open_console(page, frontend_url)
    changes = []

    def respond(route):
        if route.request.method == 'POST':
            changes.append(route.request.post_data_json['enabled'])
        enabled = changes[-1] if changes else False
        route.fulfill(json={'ok': True, 'data': {'enabled': enabled, 'registered': enabled,
                                                'can_manage': True, 'message': '已开启' if enabled else '未开启'}})

    page.route('**/api/boot-start', respond)
    page.evaluate("setView('settings'); setSettingsTab('boot-start')")
    toggle = page.locator('#bootStartEnabled')
    expect(toggle).to_be_visible()
    expect(toggle).to_be_enabled()
    expect(toggle).not_to_be_checked()
    page.once('dialog', lambda dialog: dialog.dismiss())
    toggle.click()
    expect(toggle).not_to_be_checked()
    assert changes == []
    page.on('dialog', lambda dialog: dialog.accept())
    toggle.click()
    expect(page.locator('#bootStartStatus')).to_have_text('已开启')
    expect(toggle).to_be_checked()
    toggle.click()
    expect(page.locator('#bootStartStatus')).to_have_text('未开启')
    assert changes == [True, False]
    assert not errors
