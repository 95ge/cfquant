"""文件路径参数与存储兼容的自动化回归测试。"""

import os
import pytest
from cfquant.algo import AlgoStore
from cfquant.subscription_store import SubscriptionStore
from cfquant import xtdata
from cfquant.tests.test_094_JSON序列化与参数校验 import transport
from cfquant.xttrader import XtQuantTrader
from cfquant.xttype import StockAccount


class FilePath:
    def __init__(self, path):
        self.path = path

    def __fspath__(self):
        return os.fspath(self.path)


@pytest.mark.parametrize('store_type', [SubscriptionStore, AlgoStore])
@pytest.mark.parametrize('path_type', ['str', 'path', 'pathlike', 'bytes'])
def test_store_path_types_preserve_data_and_single_owner(tmp_path, store_type, path_type):
    filename = tmp_path / '中文 目录' / 'state.sqlite3'
    paths = {'str': str(filename), 'path': filename,
             'pathlike': FilePath(filename), 'bytes': os.fsencode(filename)}
    store = store_type(paths[path_type])
    try:
        if store_type is SubscriptionStore:
            store.open_owner('test-owner-1234567890', 'test-secret-1234567890', 'client')
            store.sync('test-owner-1234567890', 0, [{
                'id': '1', 'action': 'xtdata.subscribe_quote',
                'params': {'stock_code': '000001.SZ', 'period': 'tick'},
            }], lambda spec: dict(spec, route={'bridge_id': 'test'}))
        else:
            store.save({'algo_id': 'test-task', 'state': 'PAUSED'})
        # Another path representation must address the same lock, not a new file.
        with pytest.raises(RuntimeError, match='another .* owns'):
            store_type(str(filename))
    finally:
        store.close()
    assert filename.is_file()
    assert filename.with_name(filename.name + '.lock').is_file()
    reopened = store_type(filename)
    try:
        if store_type is SubscriptionStore:
            row, = reopened.rows('test-owner-1234567890')
            assert row['desired'] == 1
            assert row['spec']['params']['stock_code'] == '000001.SZ'
        else:
            assert reopened.load() == [{'algo_id': 'test-task', 'state': 'PAUSED'}]
    finally:
        reopened.close()


@pytest.mark.parametrize('store_type', [SubscriptionStore, AlgoStore])
def test_memory_store_does_not_create_owner_lock(tmp_path, monkeypatch, store_type):
    monkeypatch.chdir(tmp_path)
    first, second = store_type(':memory:'), store_type(':memory:')
    try:
        assert first._owner_file is second._owner_file is None
        assert list(tmp_path.iterdir()) == []
    finally:
        first.close()
        second.close()


@pytest.fixture(params=['str', 'path', 'pathlike', 'bytes'])
def api_path(request, tmp_path):
    path = tmp_path / '中文 数据' / 'result.csv'
    value = {'str': str(path), 'path': path, 'pathlike': FilePath(path),
             'bytes': os.fsencode(path)}[request.param]
    return value, str(path)


def test_local_data_path_survives_rpc(transport, monkeypatch, api_path):
    value, expected = api_path
    monkeypatch.setattr(xtdata, 'get_client', lambda: transport.client)
    xtdata.get_local_data(stock_list=['000001.SZ'], data_dir=value)
    assert transport.messages[0]['params']['data_dir'] == expected


def test_local_data_default_keeps_null_directory(transport, monkeypatch):
    monkeypatch.setattr(xtdata, 'get_client', lambda: transport.client)
    xtdata.get_local_data(stock_list=['000001.SZ'])
    assert transport.messages[0]['params']['data_dir'] is None


@pytest.mark.parametrize('method', ['query_data', 'export_data'])
def test_trade_export_path_survives_rpc(transport, monkeypatch, api_path, method):
    value, expected = api_path
    trader = XtQuantTrader(account=StockAccount('OFFLINE_PATH_TEST'))
    monkeypatch.setattr(trader, '_get_client', lambda bridge_id=None: transport.client)
    getattr(trader, method)(trader.account, value, 'order')
    message, = transport.messages
    assert message['action'] == 'xttrader.' + method
    assert message['params']['args'][0] == expected


def test_invalid_path_fails_before_transport_start(transport, monkeypatch):
    monkeypatch.setattr(xtdata, 'get_client', lambda: transport.client)
    with pytest.raises(TypeError):
        xtdata.get_local_data(data_dir=object())
    assert transport.starts == 0 and transport.messages == []
