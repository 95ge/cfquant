import json
import os
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Thread

import pytest

from cfquant.binding_drafts import BindingDraftStore
from cfquant.tests.test_067_QMT策略网页配置接口 import web_config


@pytest.mark.skipif(os.name != 'nt', reason='Windows DPAPI')
def test_draft_keeps_secrets_encrypted_and_does_not_touch_applied_config(tmp_path):
    config = tmp_path / 'web.json'
    config.write_text('{"account_configs":{}}', encoding='utf-8')
    store = BindingDraftStore(config)
    key = 'a' * 32
    draft = {'schema': 1, 'fields': {'bindingQmtLoginPassword': {'value': 'synthetic-secret'},
                                   'bindingQmtDir': {'value': ''}}}
    store.save(key, draft)
    assert 'synthetic-secret' not in (store.directory/(key+'.json')).read_text(encoding='utf-8')
    assert BindingDraftStore(config).load(key)['draft'] == draft
    assert config.read_text(encoding='utf-8') == '{"account_configs":{}}'
    assert BindingDraftStore(config).load('b'*32)['draft'] is None
    store.delete(key)
    assert store.load(key)['draft'] is None


@pytest.mark.parametrize('key', ['../escape', '', 'x'*32, 'a'*33])
def test_draft_rejects_paths_outside_store(tmp_path, key):
    store = BindingDraftStore(tmp_path/'web.json')
    for operation in [lambda: store.save(key, {'schema': 1, 'fields': {}}), lambda: store.load(key), lambda: store.delete(key)]:
        with pytest.raises(ValueError): operation()
    assert not store.directory.exists()


@pytest.mark.skipif(os.name != 'nt', reason='Windows DPAPI')
@pytest.mark.parametrize('auth', ['api_key', 'management_key'])
def test_http_draft_uses_binding_auth_and_never_applies_config(web_config, tmp_path, monkeypatch, auth):
    web, config = web_config
    if auth == 'management_key':
        token_file = tmp_path / 'management.key'
        token_file.write_text('synthetic-management-key', encoding='ascii')
        monkeypatch.setenv('CFQUANT_MANAGEMENT_TOKEN_FILE', str(token_file))
        config.set_api_key('')
        headers = {'X-CFQuant-Management-Key': 'synthetic-management-key'}
    else:
        monkeypatch.delenv('CFQUANT_MANAGEMENT_TOKEN_FILE', raising=False)
        config.set_api_key('synthetic-api-key')
        headers = {'X-API-Key': 'synthetic-api-key'}
    before = config.account_configs()
    def forbidden(*args, **kwargs):
        pytest.fail('Draft requests must not apply configuration or control QMT')
    for name in ['save_account_runtime_config', 'auto_deploy_qmt_core_for_account', 'qmt_auto_login_apply_for_account']:
        monkeypatch.setattr(web, name, forbidden)
    server = ThreadingHTTPServer(('127.0.0.1', 0), web.CfquantWebHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    def request(action, authorized=True, **extra):
        conn = HTTPConnection('127.0.0.1', server.server_port, timeout=5)
        try:
            conn.request('POST', '/api/account-config/draft', json.dumps(dict(action=action, draft_id='c'*32, **extra)),
                         dict({'Content-Type': 'application/json'}, **(headers if authorized else {})))
            response = conn.getresponse()
            return response.status, json.loads(response.read()), response.getheader('Cache-Control')
        finally:
            conn.close()
    try:
        draft = {'schema': 1, 'fields': {'bindingQmtLoginPassword': {'value': 'synthetic-http-secret'}}}
        for action in ['save', 'load', 'delete']:
            assert request(action, authorized=False, draft=draft)[0] == 401
        assert not BindingDraftStore(config.path).directory.exists()
        assert request('save', draft=draft)[0] == 200
        status, body, caching = request('load')
        assert status == 200 and body['data']['draft'] == draft and caching == 'no-store'
        assert request('delete')[0] == 200
        assert request('load')[1]['data']['draft'] is None
        assert config.account_configs() == before
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
