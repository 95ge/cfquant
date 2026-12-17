"""Runtime selection, chart inspection and binding edits in the browser."""
from pathlib import Path
from cfquant.tests.test_133_教程阅读器与Python接口导航 import browser, page, frontend_url, open_app, expect
from cfquant.tests.test_151_交易监控页面 import runtime_history
from cfquant.trading_monitor import TradingMonitor


def test_rename_requires_rebind(page, frontend_url):
    row = dict(account_key='one:STOCK:paper', account_id='paper', account_type='STOCK',
        bridge_id='one', display_name='旧名称', mode='lite', qmt_dir='C:/QMT', enabled=True,
        qmt_auto_login={'enabled': False}, qmt_vm={'disable_vm': False, 'inject_mac': False})
    requests, errors = open_app(page, frontend_url, setup_required=False, account_configs={row['account_key']:row})
    saved = []
    def save(route):
        body = route.request.post_data_json
        saved.append(body)
        updated = dict(row, **body)
        route.fulfill(json={'ok':True, 'data':{'account':updated, 'account_configs':{row['account_key']:updated}, 'account_pairs':{row['account_key']:updated}}})
    page.route('**/api/qmt/processes?*', lambda route: route.fulfill(json={'ok': True, 'data': {
        'qmt_dir': row['qmt_dir'], 'running': True, 'pids': [123]}}))
    page.route('**/api/account-config', save)
    page.evaluate('key => openBindingDialog({accountKey:key})', row['account_key'])
    expect(page.locator('#bindingDisplayName')).to_have_attribute('required', '')
    page.get_by_role('button', name='账号名称填写说明').click()
    expect(page.locator('.help-tooltip-layer')).to_contain_text('主交易账户')
    page.locator('#bindingForm [name=display_name]').fill('   ')
    page.locator('#bindingForm [type=submit]').click()
    expect(page.locator('#bindingDisplayName')).to_have_attribute('aria-invalid', 'true')
    assert saved == []
    page.locator('#bindingForm [name=display_name]').fill('新名称')
    page.locator('#bindingForm [type=submit]').click()
    page.locator('#bindingQmtProcessCancelBtn').click()
    assert not saved
    page.locator('#bindingForm [type=submit]').click()
    page.locator('#bindingQmtProcessStopContinueBtn').click()
    expect(page.locator('#bindingDialogOverlay')).not_to_be_visible()
    assert len(saved) == 1 and saved[0]['auto_close_qmt'] is True
    assert saved[0]['display_name'] == '新名称' and saved[0]['bridge_id'] == 'one'
    assert not any(path == '/api/account-config/display' for _, path in requests)
    assert not page.locator('#bindingQmtProcessOverlay').is_visible()
    assert errors == []


def test_instance_selection_buffers_crosshair_and_zoom(page, frontend_url, tmp_path):
    _, errors = open_app(page, frontend_url, setup_required=False)
    data = TradingMonitor(tmp_path / 'absent.sqlite3').query()
    data['collector']['enabled'] = True
    data['nodes'] = [dict(bridge_id=key, name=name, mode=mode, channel='normal', online=True,
        performance={'available':True, 'pid':pid, 'request_queue_size':80, 'request_queue_capacity':100,
                     'send_queue':{'buffered_bytes':128, 'max_bytes':128, 'buffered_frames':10, 'max_frames':10},
                     **({'buffers':{'tcp_send':{'used':128, 'capacity':128, 'unit':'bytes', 'rejected':2}}} if mode=='system' else {})})
        for key,name,mode,pid in [('one','主 QMT','lite',1),('two','备用 QMT','socket',2),('__system__','A 程序','system',3)]]
    data['nodes'][1].update(name='账号 123456', display_name='信用交易账户')
    data['options'] = [dict(bridge_id='two', account_id='123456', account_type='CREDIT',
                            display_name='信用交易账户', bridge_name='信用交易账户')]
    data['events'] = [dict(data['options'][0], received_at=1700000000, trade_date='2023-11-15', kind='order', status=50)]
    data['series'] = [{'time':1700000000+i*60,'orders':i+1,'trades':i,'cancels':0} for i in range(30)]
    page.route('**/api/monitor?*', lambda route: route.fulfill(json={'ok':True,'data':data}))
    history_requests=[]
    def history(route):
        history_requests.append(route.request.url)
        result=runtime_history(120)
        for sample in result['samples']:
            sample['normal']['request_queue_size']=80
            sample['normal']['send_queue']={'buffered_frames':10,'buffered_bytes':128,'max_bytes':128}
        route.fulfill(json={'ok':True,'data':result})
    page.route('**/api/monitor/runtime?*', history)
    page.evaluate("() => { hideOnboardingModal({force:true}); setView('monitor', true); }")
    expect(page.locator('#monitorChart svg')).to_be_visible()
    expect(page.locator('#monitorFilters [name=account]')).to_contain_text('信用交易账户')
    expect(page.locator('#monitorNodes')).to_contain_text('信用交易账户')
    expect(page.locator('#monitorEvents')).to_contain_text('信用交易账户')
    expect(page.locator('#monitorEvents')).not_to_contain_text('123456')
    page.locator('#monitorAuto').uncheck()
    chart=page.locator('#monitorChart')
    original=float(chart.get_attribute('data-window-end'))-float(chart.get_attribute('data-window-start'))
    chart.locator('svg').hover()
    expect(chart.locator('.monitor-crosshair-horizontal')).not_to_have_attribute('hidden', '')
    expect(chart.locator('.monitor-runtime-chart-tooltip')).to_contain_text('委托')
    page.mouse.wheel(0,-200)
    page.wait_for_function('(original) => {const c=document.querySelector("#monitorChart"); return c.dataset.windowEnd-c.dataset.windowStart < original;}',arg=original)
    chart.locator('[data-zoom=reset]').click()
    assert float(chart.get_attribute('data-window-end'))-float(chart.get_attribute('data-window-start')) == original
    page.locator('#monitorTabRuntime').click()
    expect(page.locator('.monitor-runtime-target')).to_have_count(3)
    page.locator('.monitor-runtime-target').nth(1).click()
    expect(page.locator('.monitor-runtime-target').nth(1).locator('strong')).to_have_text('信用交易账户')
    expect(page.locator('#monitorSelectedTitle')).to_have_text('信用交易账户')
    expect(page.locator('#monitorPerformance')).to_contain_text('已满')
    expect(page.locator('#monitorPerformance')).to_contain_text('接近满载')
    assert not page.locator('#monitorRuntimeDetail').is_visible()
    if page.viewport_size['width'] > 760:
        left=page.locator('#monitorRuntimeTargets').bounding_box()
        right=page.locator('#monitorRuntimeSelected').bounding_box()
        assert right['x'] >= left['x']+left['width']
    assert page.locator('#monitorRuntimePanel').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    page.screenshot(path=str(Path(__file__).resolve().parents[2]/'runtime/reports'/('monitor-buffers-%s.png'%page.viewport_size['width'])))
    page.locator('#monitorSelectedHistory').click()
    expect(page.locator('#monitorRuntimeDetailTitle')).to_contain_text('信用交易账户')
    expect(page.locator('#monitorRuntimeRange')).to_have_value('minutes:1440')
    expect(page.locator('[data-runtime-chart=send_memory] svg')).to_have_count(1)
    assert 'minutes=1440' in history_requests[-1]
    chart=page.locator('[data-runtime-chart-canvas=send_memory]')
    chart.locator('[data-zoom=in]').click()
    window=chart.get_attribute('data-window-start')
    page.locator('#monitorRuntimeReload').click()
    expect(page.locator('[data-runtime-chart-canvas=send_memory]')).to_have_attribute('data-window-start',window)
    page.locator('#monitorRuntimeDetailClose').click()
    # Leave the sticky header's hover popover before targeting the instance list.
    page.mouse.move(page.viewport_size['width'] - 5, page.viewport_size['height'] - 5)
    page.locator('.monitor-runtime-target').nth(2).click()
    page.route('**/api/monitor/buffers', lambda route: route.fulfill(json={'ok':True,'data':{'configured':{'tcp_frames':16384,'tcp_mib':128,'pipe_frames':16384,'pipe_mib':128}}}))
    page.locator('#monitorBufferSettings').click()
    expect(page.locator('#monitorBufferDialog [name=tcp_mib]')).to_have_value('128')
    page.locator('#monitorBufferDialog [name=tcp_mib]').fill('256')
    page.locator('#monitorBufferDialog [type=submit]').click()
    expect(page.locator('#monitorBufferDialog [role=status]')).to_contain_text('容量已保存')
    assert errors == []
