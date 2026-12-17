from types import SimpleNamespace
from unittest.mock import Mock
from urllib.parse import urlparse

import pytest

from cfquant import boot_start as boot


def test_boot_task_registration_is_idempotent_and_removable(monkeypatch, tmp_path):
    service = Mock()
    folder = service.GetFolder.return_value
    definition = service.NewTask.return_value
    definition.Triggers.Count = 1
    trigger = definition.Triggers.Create.return_value
    trigger.Type = 8
    definition.Triggers.Item.return_value = trigger
    definition.Actions.Item.return_value = definition.Actions.Create.return_value
    task = SimpleNamespace(Enabled=True, Definition=definition)
    lookup = Mock(side_effect=[None, None, task, task, task, task, None, None, None])
    monkeypatch.setattr(boot, '_get_task', lookup)
    args = service, 'host\\admin', tmp_path, 'server.py'
    assert not boot._manage(*args, None)['enabled']
    folder.RegisterTaskDefinition.assert_not_called()
    assert boot._manage(*args, True)['enabled']
    assert boot._manage(*args, True)['enabled']
    definition.Triggers.Create.assert_called_once_with(8)
    assert definition.Principal.RunLevel == 1 and definition.Principal.LogonType == 2
    assert definition.Settings.ExecutionTimeLimit == 'PT0S'
    folder.RegisterTaskDefinition.assert_called_once_with(boot.TASK_NAME, definition, 2, args[1], '', 2)
    assert not boot._manage(*args, False)['registered']
    assert not boot._manage(*args, False)['registered']
    folder.DeleteTask.assert_called_once_with(boot.TASK_NAME, 0)


@pytest.mark.parametrize('host,origin,authenticated,body,status', [
    ('192.168.1.5', '', True, {'enabled': True}, 403),
    ('127.0.0.1', 'https://example.org', True, {'enabled': True}, 403),
    ('127.0.0.1', '', False, {'enabled': True}, 403),
    ('127.0.0.1', '', True, {'enabled': 'false'}, 400),
    ('127.0.0.1', '', True, {'enabled': True, 'path': 'other'}, 400),
    ('127.0.0.1', 'http://localhost:8765', True, {'enabled': False}, 200),
])
def test_boot_api(monkeypatch, host, origin, authenticated, body, status):
    from cfquant import runtime_services as web
    handler = object.__new__(web.CfquantWebHandler)
    handler.client_address = (host, 1234)
    handler.command = 'POST'
    handler.headers = {'Host': 'localhost:8765', 'Origin': origin, 'Content-Type': 'application/json'}
    handler._web_token_valid = Mock(return_value=authenticated)
    handler._api_key_valid = Mock(return_value=False)
    handler._read_json_body = Mock(return_value=body)
    handler._write_json = Mock()
    manage = Mock(return_value={'enabled': False})
    monkeypatch.setattr(boot, 'boot_start', manage)
    handler._handle_boot_start(urlparse('/api/boot-start'))
    assert handler._write_json.call_args.kwargs.get('status', 200) == status
    if status == 200:
        manage.assert_called_once_with(web.BASE_DIR, web.STATE_DIR, web.RUNTIME_DIR, False)
    else:
        manage.assert_not_called()


def test_non_admin_cannot_register(monkeypatch, tmp_path):
    monkeypatch.setattr(boot.sys, 'platform', 'win32')
    monkeypatch.setattr(boot.ctypes, 'windll', SimpleNamespace(shell32=SimpleNamespace(IsUserAnAdmin=lambda: 0)), raising=False)
    assert not boot.boot_start(tmp_path, tmp_path, tmp_path)['can_manage']
    with pytest.raises(PermissionError, match='管理员'):
        boot.boot_start(tmp_path, tmp_path, tmp_path, True)
