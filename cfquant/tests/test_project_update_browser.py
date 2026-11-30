"""Progress regressions against the real frontend with offline API fixtures."""
from cfquant.tests.test_tutorial_reader import browser, expect, frontend_url, open_app, page


def test_download_does_not_advance_on_a_timer_and_shows_actual_transfer(page, frontend_url):
    _, errors = open_app(page, frontend_url, setup_required=False)
    page.evaluate("""() => {
        openQmtUpdateProgress('project-official', '完整版本更新', '准备更新');
        applyProjectUpdateOperation({busy:true, operation_id:'fixture', revision:1, phase:'download',
          source:'官网', message:'正在下载', completed_bytes:1048576, total_bytes:4194304, bytes_per_second:524288});
    }""")
    expect(page.locator('#qmtUpdateProgressPercent')).to_have_text('当前阶段 25%')
    expect(page.locator('#qmtUpdateProgressMetrics')).to_contain_text('1.00 MB / 4.00 MB')
    page.wait_for_timeout(1800)
    assert page.evaluate("state.qmtUpdateProgress.steps[state.qmtUpdateProgress.stepIndex].key") == 'download'
    page.evaluate("""() => applyProjectUpdateOperation({busy:true, operation_id:'fixture', revision:2,
        phase:'download', source:'GitHub', fallback_reason:'HTTP 503', message:'已切换到 GitHub',
        completed_bytes:524288, total_bytes:null})""")
    expect(page.locator('#qmtUpdateProgressSource')).to_contain_text('GitHub')
    expect(page.locator('#qmtUpdateProgressMetrics')).to_contain_text('总大小未知')
    expect(page.locator('#qmtUpdateProgressPercent')).to_have_text('处理中')
    assert page.evaluate("state.qmtUpdateProgress.steps[state.qmtUpdateProgress.stepIndex].key") == 'download'
    assert errors == []


def test_installation_progress_ignores_stale_replies_and_other_operations(page, frontend_url):
    _, errors = open_app(page, frontend_url, setup_required=False)
    page.evaluate("""() => {
        openQmtUpdateProgress('project-official', '完整版本更新', '准备更新');
        applyProjectUpdateOperation({busy:true, operation_id:'fixture', revision:10, phase:'install',
          message:'正在安装版本文件', completed_files:25, total_files:100});
        applyProjectUpdateOperation({busy:true, operation_id:'fixture', revision:9, phase:'download', message:'过期响应'});
        applyProjectUpdateOperation({busy:true, operation_id:'different', revision:30, phase:'backup', message:'其他任务'});
    }""")
    expect(page.locator('#qmtUpdateProgressPercent')).to_have_text('当前阶段 25%')
    expect(page.locator('#qmtUpdateProgressMetrics')).to_contain_text('25 / 100')
    expect(page.locator('#qmtUpdateProgressDetail')).to_have_text('正在安装版本文件')
    assert page.evaluate("state.qmtUpdateProgress.steps[state.qmtUpdateProgress.stepIndex].key") == 'install'
    bounds = page.locator('#qmtUpdateProgressOverlay .update-progress-dialog').bounding_box()
    assert bounds['x'] >= 0 and bounds['x'] + bounds['width'] <= page.viewport_size['width'] + 1
    assert errors == []


def test_monitor_has_one_request_at_a_time_and_discards_reply_after_stop(page, frontend_url):
    _, errors = open_app(page, frontend_url, setup_required=False)
    result = page.evaluate("""async () => {
        openQmtUpdateProgress('project-official', '更新', '准备');
        const original = api;
        let pending=0, maxPending=0, calls=0, resolveRequest;
        api = async path => {
          if(path !== '/api/project-updates/progress') return original(path);
          calls++; pending++; maxPending=Math.max(maxPending,pending);
          return new Promise(resolve => {resolveRequest = () => {pending--; resolve({busy:true,
            operation_id:'fixture', revision:1, phase:'download', message:'迟到的下载响应'});};});
        };
        const stop = startProjectUpdateOperationMonitor();
        await new Promise(resolve => setTimeout(resolve, 1300));
        stop();
        setQmtUpdateProgressStep('restart', '正在恢复服务');
        resolveRequest();
        await new Promise(resolve => setTimeout(resolve, 20));
        api = original;
        return {calls, maxPending, detail:state.qmtUpdateProgress.detail};
    }""")
    assert result == dict(calls=1, maxPending=1, detail='正在恢复服务')
    assert errors == []


def test_qmt_restart_failure_is_not_shown_as_success(page, frontend_url):
    _, errors = open_app(page, frontend_url, setup_required=False)
    page.route('**/api/health*', lambda route: route.fulfill(json={'ok':True,'data':{'status':'ok'}}))
    page.route('**/api/qmt/processes/start', lambda route: route.fulfill(json={
        'ok':True, 'data':{'targets':[{'qmt_dir':'fixture-QMT','after':{'running':False}}]}}))
    result = page.evaluate("""async () => {
        openQmtUpdateProgress('project-official','更新','正在恢复');
        state.updateQmtRestartTargets=[{qmt_dir:'fixture-QMT'}];
        const result = await handleProjectReload({next_url:location.href}, '重启', {},
          {navigate:false, initialDelayMs:0, pollIntervalMs:20, timeoutMs:500});
        return {result, status:state.qmtUpdateProgress.status};
    }""")
    assert result['status'] == 'error' and result['result']['qmt_started'] is False
    expect(page.locator('#qmtUpdateProgressCloseBtn')).to_be_enabled()
    assert errors == []


def test_partial_installation_never_displays_completion(page, frontend_url):
    _, errors = open_app(page, frontend_url, setup_required=False)
    page.evaluate("""() => {
        openQmtUpdateProgress('project-official','更新','正在同步');
        finishQmtUpdateProgress({update_completed:false, qmt_core_deploy:{summary:{ok:false,message:'交易端同步失败'}}});
    }""")
    expect(page.locator('#qmtUpdateProgressPercent')).to_have_text('未完成')
    expect(page.locator('#qmtUpdateProgressDetail')).to_contain_text('交易端同步失败')
    assert page.evaluate('state.qmtUpdateProgress.status') == 'error'
    assert errors == []
