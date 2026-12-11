"""QMT策略自动恢复的自动化回归测试。"""

import copy
import threading

import pytest

from cfquant.qmt_strategy_deploy import normalize_strategy_settings
from cfquant.qmt_strategy_recovery import (
    QmtStrategyRecovery, QmtStrategyRecoveryScheduler, QtStrategyBackend,
    RecoveryJournal, UnsupportedQmt, expected_models, confirm_recovery_bridge,
)


@pytest.fixture
def recovery_case(tmp_path):
    root = tmp_path / "terminal"
    (root / "bin.x64").mkdir(parents=True)
    settings = normalize_strategy_settings(dict(enabled=True, autorun=True, live=True))
    row = dict(account_key="binding", account_id="TEST001", enabled=True, mode="lite",
               qmt_dir=str(root), qmt_strategy=settings)
    accounts = {"binding": row}
    job = dict(account_key="binding", account_id="TEST001", enabled=True, mode="lite",
               root=str(root), settings=copy.deepcopy(settings), generation="g1", roles=[{
                   "name": "CFQ_TEST001_LITE", "role": "normal", "model_id": "7",
                   "model_prepared": True, "resolved_account_key": "test-account-key",
                   "control_sync": {"pid": 123, "state": "running", "last_success_at": 1000},
               }])
    calls, now = [], [1000]

    class Backend:
        pid = 123
        running = False
        outcome = {"outcome": "start_requested", "requested": True}
        def snapshot(self):
            return {"models": copy.deepcopy(self.models), "whitelist_ready": True}
        def start_strategy(self, expected):
            calls.append(expected)
            return self.outcome
        def close(self):
            self.closed = True
        def notices(self):
            return []

    backend = Backend()
    backend.models = [dict(expected_models(job, accounts)[0], running=False),
                      dict(name="USER_STRATEGY", running=False),
                      dict(name="CFQ_TEST001_CTYPES", running=False)]
    controller = QmtStrategyRecovery(lambda: accounts, backend_factory=lambda root: backend, clock=lambda: now[0],
                                    event_sink=lambda event: None, notice_probe=lambda *a: False)
    return controller, backend, calls, now, job, accounts


def test_only_stopped_bound_mode_is_requested(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    result = recovery(job)
    assert result["state"] == "start_requested"
    assert [row["name"] for row in calls] == ["CFQ_TEST001_LITE"]
    assert backend.closed
    backend.models[0]["running"] = True
    now[0] += 20
    assert recovery(job)["state"] == "running"
    assert len(calls) == 1


@pytest.mark.parametrize("incompatible", [False, True])
@pytest.mark.parametrize("operation_seconds", [0, 65])
def test_native_crash_degrades_recovery_and_popup_does_not_cause_crash_loop(recovery_case, incompatible, operation_seconds):
    from cfquant.qmt_native_worker import QmtAutomationError
    from cfquant.qmt_dependencies import QmtDependencyError
    recovery, backend, calls, now, job, accounts = recovery_case
    attaches = []
    def crash(root):
        attaches.append(root)
        now[0] += operation_seconds
        raise (QmtDependencyError if incompatible else QmtAutomationError)("native worker unavailable")
    recovery.backend_factory = crash
    recovery.notice_probe = lambda *a: [123]
    assert recovery(job)["state"] == "unavailable"
    now[0] += 1
    recovery(job)
    assert len(attaches) == 1
    now[0] += 60
    recovery(job)
    assert len(attaches) == 2 and not calls


def test_old_restart_failure_preserves_its_cooldown_during_policy_migration(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    job['recovery'] = {'pid': 123, 'generation': 'g1', 'attempts': {'CFQ_TEST001_LITE': 5},
                       'state': 'terminal_restart_failed', 'next_check_at': 1060, 'retry_after': 999}
    restarts = []
    recovery.terminal_restart = lambda *args: restarts.append(True)
    assert recovery(job, immediate=True)['state'] == 'backoff'
    now[0] = 1059
    assert recovery(job, immediate=True)['state'] == 'backoff'
    assert not calls and not restarts
    now[0] = 1060
    result = recovery(job, immediate=True)
    assert result['stop_observations']['CFQ_TEST001_LITE']['checks'] == 0
    assert not calls and not restarts


@pytest.mark.parametrize("change", ["account", "mode", "root", "disabled", "manual", "removed", "pending_import", "old_generation"])
def test_ineligible_bindings_never_attach(recovery_case, change):
    recovery, backend, calls, now, job, accounts = recovery_case
    row = accounts["binding"]
    if change == "account": row["account_id"] = "OTHER"
    if change == "mode": row["mode"] = "ctypes"
    if change == "root": row["qmt_dir"] += "-other"
    if change == "disabled": row["enabled"] = False
    if change == "manual": row["qmt_strategy"]["autorun"] = False
    if change == "removed": accounts.clear()
    if change == "pending_import": job["roles"][0]["reimport_required"] = True
    if change == "old_generation": job["control_generation"] = "previous"
    recovery.backend_factory = lambda root: pytest.fail("must not attach")
    assert recovery(job)["state"] == "ineligible"
    assert not calls


@pytest.fixture
def notice_case(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    events, actions = [], []
    notice = {"hwnd": "456", "text": "[防外接] Python进程访问了网络地址 [192.0.2.1]，策略运行中止！"}
    visible = [True]
    backend.notices = lambda: [notice] if visible[0] else []
    def dismiss(found, expected):
        assert events[-1]["event"] == "illegal_ip_detected"  # Journal precedes dismissal.
        actions.append("dismiss")
        visible[0] = False
        return {"closed": True, "outcome": "closed"}
    backend.dismiss_notice = dismiss
    recovery.event_sink = events.append
    recovery.bridge_verifier = lambda job, pid: True
    return recovery_case, events, actions, visible


def test_popup_close_and_submission_are_not_success_until_bridge_confirmed(notice_case):
    (recovery, backend, calls, now, job, accounts), events, actions, visible = notice_case
    recovery.bridge_verifier = lambda job, pid: False
    result = recovery(job)
    assert result["incident"]["dismissed"] and not result["incident"].get("handled")
    assert actions == ["dismiss"] and len(calls) == 1
    backend.models[0]["running"] = True
    now[0] += 1
    recovery(job)
    assert not any(e["event"] == "illegal_ip_handled" for e in events)
    recovery.bridge_verifier = lambda job, pid: True
    now[0] += 1
    assert recovery(job)["incident"]["handled"]
    now[0] += 20
    recovery(job)
    assert [e["event"] for e in events].count("illegal_ip_handled") == 1
    assert len({e["event_id"] for e in events}) == 1


def test_recovered_strategy_still_closes_remaining_popup_without_restart(notice_case):
    (recovery, backend, calls, now, job, accounts), events, actions, visible = notice_case
    backend.models[0]["running"] = True
    recovery.terminal_restart = lambda *args: pytest.fail("running terminal must not restart")
    result = recovery(job)
    assert result["state"] == "running"
    assert result["incident"]["dismissed"] and result["incident"]["handled"]
    assert actions == ["dismiss"] and not visible[0] and not calls
    assert [event["event"] for event in events] == [
        "illegal_ip_detected", "illegal_ip_popup_result", "illegal_ip_handled",
    ]
    now[0] += 20
    recovery(job)
    assert actions == ["dismiss"] and len(events) == 3 and not calls


def test_warning_closure_refused_after_message_changed(notice_case):
    (recovery, backend, calls, now, job, accounts), events, actions, visible = notice_case
    backend.models[0]["running"] = True
    backend.dismiss_notice = lambda *a: {"closed": False, "outcome": "message_changed"}
    result = recovery(job)
    assert not result["incident"]["dismissed"]
    assert not result["incident"].get("handled")
    assert not any(e["event"] == "illegal_ip_handled" for e in events)


def test_detection_journal_failure_preserves_popup_and_retries_recording(notice_case):
    (recovery, backend, calls, now, job, accounts), events, actions, visible = notice_case
    def fail(event):
        raise OSError("disk full")
    recovery.event_sink = fail
    assert recovery(job)["state"] == "unavailable"
    assert not calls and not actions and visible[0]
    now[0] += 60
    recovery.event_sink = events.append
    recovery(job)
    assert actions == ["dismiss"]
    assert events[0]["event"] == "illegal_ip_detected"


def test_binding_change_during_notice_scan_prevents_dismissal(notice_case):
    (recovery, backend, calls, now, job, accounts), events, actions, visible = notice_case
    previous = backend.notices
    def scan():
        accounts["binding"]["enabled"] = False
        return previous()
    backend.notices = scan
    assert recovery(job)["state"] == "unavailable"
    assert not actions and not calls and not events


def test_inspection_never_dismisses_or_logs_warning(notice_case):
    (recovery, backend, calls, now, job, accounts), events, actions, visible = notice_case
    recovery(job, inspect_only=True)
    assert not actions and not calls and not events


def test_popup_detection_bypasses_native_poll_delay(notice_case):
    (recovery, backend, calls, now, job, accounts), events, actions, visible = notice_case
    job["recovery"] = dict(pid=123, main_hwnd=456, generation="g1", next_check_at=now[0] + 5)
    recovery.notice_probe = lambda *a: [789]
    recovery(job)
    assert actions == ["dismiss"]


def test_notice_scan_uses_main_window_and_continues_after_disappearing_popup(monkeypatch):
    from types import SimpleNamespace
    import cfquant.qmt_strategy_recovery as module

    backend = QtStrategyBackend.__new__(QtStrategyBackend)
    backend.pid, backend.main_hwnd = 123, 100
    backend.capabilities = {"can_read_notices": True}
    notice = {"hwnd": "202", "text": "非法IP:192.0.2.1:18028"}
    scanned = []

    def read(hwnd, main_hwnd):
        scanned.append((hwnd, main_hwnd))
        return {"result": None if hwnd == "201" else notice}

    backend.api = SimpleNamespace(illegalipnotice=read)
    monkeypatch.setattr(module, "visible_notice_windows", lambda *args: [201, 202])
    assert backend.notices() == [notice]
    assert scanned == [("201", "100"), ("202", "100")]


def test_journal_appends_utf8_and_event_identity(tmp_path):
    import json
    journal = RecoveryJournal(tmp_path)
    journal({"event": "illegal_ip_detected", "event_id": "one", "message": "非法 IP 告警"})
    journal({"event": "illegal_ip_handled", "event_id": "one", "message": "处理成功"})
    lines = next(tmp_path.glob("*.jsonl")).read_text(encoding="utf-8").splitlines()
    events = [json.loads(line) for line in lines]
    assert [event["message"] for event in events] == ["非法 IP 告警", "处理成功"]
    assert all(event["timestamp"] and event["event_id"] == "one" for event in events)


@pytest.mark.parametrize("mismatch", ["pid", "generation", "role", "runtime_key", "state", None])
def test_bridge_confirmation_requires_current_process_and_scope(recovery_case, monkeypatch, mismatch):
    import cfquant.qmt_strategy_recovery as module
    from cfquant.qmt_strategy_deploy import _digest
    import os
    recovery, backend, calls, now, job, accounts = recovery_case
    job["roles"][0]["identity"] = {}
    reply = dict(pid=123, generation="g1", role="normal", state="running",
                 runtime_key=_digest([os.path.normcase(job["root"]), job["account_id"]])[:24])
    if mismatch:
        reply[mismatch] = "different"
    closed = []
    class Pipe:
        def __call__(self, *a): return reply
        def close(self): closed.append(True)
    monkeypatch.setattr(module, "PipeStrategyController", Pipe)
    assert confirm_recovery_bridge(job, 123) is (mismatch is None)
    assert closed == [True]


@pytest.mark.parametrize("field", ["id", "account", "m_strAccountKey", "runMode", "startupAutorun", "stock", "peroid"])
def test_native_identity_mismatch_prevents_start(recovery_case, field):
    recovery, backend, calls, now, job, accounts = recovery_case
    backend.models[0][field] = "different"
    assert recovery(job)["state"] == "unavailable"
    assert not calls


def test_duplicate_name_prevents_start(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    backend.models.append(copy.deepcopy(backend.models[0]))
    assert recovery(job)["state"] == "unavailable"
    assert not calls


def test_binding_changed_during_attach_prevents_start(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    def attach(root):
        accounts["binding"]["mode"] = "ctypes"
        return backend
    recovery.backend_factory = attach
    assert recovery(job)["state"] == "binding_changed"
    assert not calls


def test_replaced_deployment_prevents_start(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    current = [True]
    recovery.job_is_current = lambda job: current[0]
    snapshot = backend.snapshot
    def replaced():
        current[0] = False
        return snapshot()
    backend.snapshot = replaced
    assert recovery(job)["state"] == "binding_changed"
    assert not calls


def test_running_model_with_dead_pipe_is_not_duplicated(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    backend.models[0]["running"] = True
    job["roles"][0]["control_sync"] = {}
    result = recovery(job)
    assert result["state"] == "running" and not result["bridge_confirmed"]
    assert not calls


def test_inspect_does_not_start(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    assert recovery(job, inspect_only=True)["state"] == "stopped"
    assert not calls


@pytest.mark.parametrize('changed_identity', ['pid', 'generation'])
def test_observations_and_pending_start_survive_controller_recreation(recovery_case, changed_identity):
    recovery, backend, calls, now, job, accounts = recovery_case
    assert recovery(job)['state'] == 'start_requested'
    for check in range(1, 21):
        recovery = QmtStrategyRecovery(lambda: accounts, backend_factory=lambda root: backend, clock=lambda: now[0],
                                      event_sink=lambda event: None, notice_probe=lambda *a: False)
        now[0] += 5
        result = recovery(job)
        assert result['state'] == ('backoff' if check < 20 else 'retry_exhausted')
        assert result['stop_observations']['CFQ_TEST001_LITE']['checks'] == check
    assert len(calls) == 1
    if changed_identity == 'pid':
        backend.pid = 456
    else:
        job['generation'] = 'g2'
    now[0] += 5
    assert recovery(job)["state"] == "start_requested"
    assert len(calls) == 2
    assert job['recovery']['stop_observations']['CFQ_TEST001_LITE']['checks'] == 0


@pytest.mark.parametrize('probe', ['poll', 'immediate', 'popup'])
def test_twenty_five_second_checks_restart_once_and_record_both_pids(recovery_case, probe):
    recovery, backend, calls, now, job, accounts = recovery_case
    events, restarts = [], []
    recovery.event_sink = events.append
    recovery.notice_probe = lambda *args: probe == 'popup'
    def restart(current_job, status):
        restarts.append(now[0])
        return {'pid': 456, 'qmt_dir': job['root'], 'restarted': True}
    recovery.terminal_restart = restart
    start = now[0]
    assert recovery(job)['state'] == 'start_requested'
    for elapsed in range(1, 101):
        now[0] = start + elapsed
        result = recovery(job, immediate=probe == 'immediate')
        assert result['stop_observations']['CFQ_TEST001_LITE']['checks'] == elapsed // 5
        assert len(calls) == 1
        if elapsed < 100:
            assert not restarts
    assert now[0] - start == 100
    assert result['state'] == 'terminal_restart_requested'
    assert result['terminal_restart']['pid'] == 456 and 'error' not in result
    assert restarts == [now[0]] and len(calls) == 1
    event = events[-1]
    assert event['event'] == 'qmt_process_restart_requested'
    assert event['pid'] == event['previous_pid'] == 123 and event['new_pid'] == 456
    assert event['account_key'] == 'binding' and event['generation'] == 'g1'
    now[0] += 2
    assert recovery(job, immediate=True)['state'] == 'terminal_restart_pending'
    assert len(restarts) == 1


def observe_stopped(recovery_case, checks):
    recovery, backend, calls, now, job, accounts = recovery_case
    assert recovery(job, immediate=True)['state'] == 'start_requested'
    for _ in range(checks):
        now[0] += 5
        recovery(job, immediate=True)


def test_running_on_twentieth_check_clears_sequence_before_a_new_stop(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    observe_stopped(recovery_case, 19)
    restarts = []
    recovery.terminal_restart = lambda *args: restarts.append(True)
    now[0] += 5
    backend.models[0]['running'] = True
    assert recovery(job, immediate=True)['state'] == 'running'
    assert len(calls) == 1 and not restarts
    assert job['recovery']['stop_observations'] == {} and job['recovery']['attempts'] == {}
    backend.models[0]['running'] = False
    now[0] += 5
    assert recovery(job)['state'] == 'start_requested'
    assert len(calls) == 2 and not restarts
    assert job['recovery']['stop_observations']['CFQ_TEST001_LITE']['checks'] == 0


@pytest.mark.parametrize('interruption', ['login', 'unsupported', 'query_error', 'unknown', 'missing_start', 'whitelist'])
def test_unknown_or_unsupported_state_breaks_consecutive_checks_without_resubmitting(recovery_case, interruption):
    from cfquant.qmt_strategy_recovery import QmtNotReady
    recovery, backend, calls, now, job, accounts = recovery_case
    observe_stopped(recovery_case, 19)
    snapshot = backend.snapshot
    restarts = []
    def restart(*args):
        restarts.append(now[0])
        return {'pid': 456}
    recovery.terminal_restart = restart
    def interrupted_snapshot():
        if interruption in ('login', 'unsupported', 'query_error'):
            error = {'login': QmtNotReady, 'unsupported': UnsupportedQmt, 'query_error': RuntimeError}[interruption]
            raise error('snapshot unavailable')
        result = snapshot()
        if interruption == 'unknown':
            result['models'][0]['running'] = None
        elif interruption == 'whitelist':
            result['whitelist_ready'] = False
        else:
            result['capabilities'] = {'can_query': True, 'can_start': False}
        return result
    backend.snapshot = interrupted_snapshot
    now[0] += 5
    result = recovery(job)
    assert result['state'] in ('unavailable', 'unsupported', 'detection_only', 'waiting_whitelist')
    observation = result['stop_observations']['CFQ_TEST001_LITE']
    assert observation['checks'] == 0 and observation['start_pending']
    assert len(calls) == 1 and not restarts
    backend.snapshot = snapshot
    now[0] += 60
    result = recovery(job)
    assert result['stop_observations']['CFQ_TEST001_LITE']['checks'] == 1
    assert len(calls) == 1 and not restarts
    for check in range(2, 21):
        now[0] += 5
        result = recovery(job)
        if check < 20:
            assert not restarts
    assert result['state'] == 'terminal_restart_requested'
    assert len(calls) == len(restarts) == 1


def test_elapsed_time_and_read_only_inspections_do_not_replace_stopped_checks(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    observe_stopped(recovery_case, 0)
    for _ in range(25):
        now[0] += 5
        result = recovery(job, inspect_only=True)
        assert result['stop_observations']['CFQ_TEST001_LITE']['checks'] == 0
    now[0] += 500
    result = recovery(job)
    assert result['stop_observations']['CFQ_TEST001_LITE']['checks'] == 1
    assert result['state'] == 'backoff' and len(calls) == 1


@pytest.mark.parametrize('old_attempts', [5, 10])
def test_old_start_attempts_migrate_to_a_fresh_observation_window(recovery_case, old_attempts):
    recovery, backend, calls, now, job, accounts = recovery_case
    job['recovery'] = {'pid': 123, 'generation': 'g1', 'attempts': {'CFQ_TEST001_LITE': old_attempts},
                       'state': 'backoff', 'retry_after': now[0] + 300}
    result = recovery(job)
    assert result['state'] == 'backoff'
    assert result['stop_observations']['CFQ_TEST001_LITE']['checks'] == 0
    for check in range(1, 21):
        now[0] += 5
        result = recovery(job)
        assert result['state'] == ('backoff' if check < 20 else 'retry_exhausted')
    assert not calls


def test_checks_are_per_model_and_running_sibling_cannot_complete_another_sequence(recovery_case, monkeypatch):
    import cfquant.qmt_strategy_recovery as module
    recovery, backend, calls, now, job, accounts = recovery_case
    first = expected_models(job, accounts)[0]
    second = dict(first, id='8', name='CFQ_TEST001_TRADE')
    monkeypatch.setattr(module, 'expected_models', lambda *args: [first, second])
    backend.models = [dict(first, running=False), dict(second, running=True)]
    observe_stopped(recovery_case, 19)
    backend.models[0]['running'] = True
    backend.models[1]['running'] = False
    now[0] += 5
    result = recovery(job)
    assert result['state'] == 'start_requested'
    assert first['name'] not in result['stop_observations']
    assert result['stop_observations'][second['name']]['checks'] == 0
    now[0] += 5
    result = recovery(job)
    assert result['state'] == 'backoff'
    assert result['stop_observations'][second['name']]['checks'] == 1
    assert calls == [first, second]


def test_observation_window_begins_after_native_start_reply(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    snapshot = backend.snapshot
    def slow_snapshot():
        now[0] += 25
        return snapshot()
    backend.snapshot = slow_snapshot
    start_strategy = backend.start_strategy
    def slow_start(expected):
        now[0] += 10
        return start_strategy(expected)
    backend.start_strategy = slow_start
    result = recovery(job)
    assert result['last_started_at'] == 1025
    assert result['retry_after'] == 1040
    assert result['stop_observations']['CFQ_TEST001_LITE']['checks'] == 0


def test_unsubmitted_sibling_does_not_resubmit_or_count_as_a_failed_start(recovery_case, monkeypatch):
    import cfquant.qmt_strategy_recovery as module
    recovery, backend, calls, now, job, accounts = recovery_case
    first = expected_models(job, accounts)[0]
    second = dict(first, id='8', name='CFQ_TEST001_TRADE')
    monkeypatch.setattr(module, 'expected_models', lambda *args: [first, second])
    backend.models = [dict(first, running=False), dict(second, running=False)]
    def start(model):
        calls.append(model)
        return ({'outcome': 'start_requested', 'requested': True} if model == first
                else {'outcome': 'waiting_whitelist', 'requested': False})
    backend.start_strategy = start
    recovery(job)
    assert job['recovery']['attempts'] == {first['name']: 1, second['name']: 0}
    assert job['recovery']['retry_after'] == 1005
    now[0] += 4
    assert recovery(job, immediate=True)['state'] == 'backoff'
    assert len(calls) == 2
    now[0] += 1
    assert recovery(job, immediate=True)['state'] == 'waiting_whitelist'
    assert calls == [first, second, second]
    observations = job['recovery']['stop_observations']
    assert observations[first['name']]['checks'] == 1
    assert observations[second['name']]['checks'] == 0


def test_restart_journal_failure_preserves_acknowledged_restart(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    observe_stopped(recovery_case, 19)
    restarts = []
    def restart(*args):
        restarts.append(True)
        return {'pid': 456}
    def failed_journal(event):
        raise OSError('journal unavailable')
    recovery.terminal_restart = restart
    recovery.event_sink = failed_journal
    now[0] += 5
    result = recovery(job)
    assert result['state'] == 'terminal_restart_requested'
    assert result['terminal_restart_log_error'] == 'journal unavailable'
    assert result['terminal_restart']['pid'] == 456 and 'error' not in result
    now[0] += 2
    assert recovery(job, immediate=True)['state'] == 'terminal_restart_pending'
    assert len(restarts) == 1 and len(calls) == 1


@pytest.mark.parametrize('failure', ['raise', 'empty'])
def test_failed_terminal_restart_enforces_interval_for_immediate_requests(recovery_case, failure):
    recovery, backend, calls, now, job, accounts = recovery_case
    observe_stopped(recovery_case, 19)
    restarts = []
    def restart(*args):
        restarts.append(now[0])
        if failure == 'raise':
            raise RuntimeError('terminal unavailable')
        return None
    recovery.terminal_restart = restart
    recovery.notice_probe = lambda *args: True
    now[0] += 5
    assert recovery(job)['state'] == 'terminal_restart_failed'
    now[0] += 59
    assert recovery(job, immediate=True)['state'] == 'backoff'
    assert len(restarts) == 1
    now[0] += 1
    assert recovery(job, immediate=True)['state'] == 'terminal_restart_failed'
    assert restarts == [1100, 1160] and len(calls) == 1


def test_event_details_cannot_override_binding_identity(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    events = []
    recovery.event_sink = events.append
    recovery._event(job, {'pid': 123}, 'probe', pid=456, account_id='OTHER',
                    account_key='other', generation='g2', new_pid=456)
    assert events[0]['pid'] == 123 and events[0]['new_pid'] == 456
    assert events[0]['account_id'] == 'TEST001' and events[0]['account_key'] == 'binding'
    assert events[0]['generation'] == 'g1'


def test_ambiguous_native_error_does_not_immediately_retry(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    def timeout(expected):
        calls.append(expected)
        raise TimeoutError("reply lost")
    backend.start_strategy = timeout
    assert recovery(job)["state"] == "unavailable"
    now[0] += 20
    recovery(job)
    assert len(calls) == 1
    assert job["recovery"]["attempts"] == {"CFQ_TEST001_LITE": 1}
    now[0] += 40
    result = recovery(job)
    assert result['state'] == 'backoff'
    assert result['stop_observations']['CFQ_TEST001_LITE']['checks'] == 1
    assert len(calls) == 1


def test_whitelist_not_ready_does_not_consume_retries(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    backend.outcome = {"outcome": "waiting_whitelist", "requested": False}
    for _ in range(6):
        assert recovery(job)["state"] == "waiting_whitelist"
        now[0] += 20
    assert job["recovery"]["attempts"] == {"CFQ_TEST001_LITE": 0}


@pytest.mark.parametrize('can_query', [True, False])
def test_backend_uses_live_capabilities_instead_of_file_hash(tmp_path, monkeypatch, can_query):
    from types import SimpleNamespace
    from cfquant.qmt_component_login import QtLoginBackend
    directory = tmp_path / "bin.x64"
    directory.mkdir()
    (directory / "Formula.dll").write_bytes(b"another broker or version")
    closed = []
    def attach(self, directory, *, agent_extension, strategy):
        assert strategy and 'strategycapabilities' in agent_extension
        self.api = SimpleNamespace(strategycapabilities=lambda: {
            'can_query': can_query, 'can_read_notices': False, 'missing_query': [] if can_query else ['isFomrulaRun']})
    monkeypatch.setattr(QtLoginBackend, '__init__', attach)
    monkeypatch.setattr(QtLoginBackend, 'already_logged_in', lambda self: True)
    monkeypatch.setattr(QtLoginBackend, 'close', lambda self: closed.append(True))
    if can_query:
        backend = QtStrategyBackend(tmp_path)
        assert backend.notices() == []
        assert not closed
        backend.close()
    else:
        with pytest.raises(UnsupportedQmt, match='isFomrulaRun'):
            QtStrategyBackend(tmp_path)
    assert closed == [True]


@pytest.mark.parametrize('running', [True, False])
@pytest.mark.parametrize('inspect_only', [True, False])
def test_query_continues_without_start_api_or_retry_consumption(recovery_case, running, inspect_only):
    recovery, backend, calls, now, job, accounts = recovery_case
    backend.models[0]['running'] = running
    snapshot = backend.snapshot
    backend.snapshot = lambda: dict(snapshot(), capabilities={'can_query': True, 'can_start': False})
    for _ in range(2):
        result = recovery(job, inspect_only=inspect_only)
        assert result['state'] == ('running' if running else 'stopped' if inspect_only else 'detection_only')
        assert result['strategies'][0]['running'] is running
        assert not result.get('attempts') and not result.get('retry_after')
        assert not calls
        now[0] += 20


def test_optional_notice_scan_failure_does_not_disable_strategy_detection(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    backend.models[0]['running'] = True
    backend.notices = lambda: (_ for _ in ()).throw(RuntimeError('message layout unavailable'))
    result = recovery(job)
    assert result['state'] == 'running' and result['notice_error'] == 'message layout unavailable'
    assert not calls


def test_detection_only_is_visible_to_user(recovery_case, tmp_path):
    from types import SimpleNamespace
    recovery, backend, calls, now, job, accounts = recovery_case
    manager = SimpleNamespace(lock=threading.RLock(), jobs={'one': job})
    scheduler = QmtStrategyRecoveryScheduler(manager, lambda: accounts, tmp_path / 'status.json')
    import time
    scheduler.states = {'one': dict(state='detection_only', generation='g1', last_checked_at=time.time())}
    status = scheduler.decorate('binding', {'targets': [{'root': job['root'], 'state': 'waiting_start'}]})
    assert status['targets'][0]['state'] == 'waiting_manual_start'
    assert '手动启动' in status['targets'][0]['message']


def test_scheduler_rechecks_live_job_after_snapshot(recovery_case, tmp_path):
    from types import SimpleNamespace
    recovery, backend, calls, now, job, accounts = recovery_case
    manager = SimpleNamespace(lock=threading.RLock(), jobs={"one": job})
    scheduler = QmtStrategyRecoveryScheduler(manager, lambda: accounts, tmp_path / "status.json")
    original = backend.snapshot
    def snapshot():
        manager.jobs["one"]["generation"] = "new-generation"
        return original()
    backend.snapshot = snapshot
    scheduler.recovery.backend_factory = lambda root: backend
    scheduler.run_once()
    assert scheduler.states["one"]["state"] == "binding_changed"
    assert not calls
