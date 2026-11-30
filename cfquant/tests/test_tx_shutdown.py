"""SDK shutdown regressions independent of transport implementation."""
import queue
import threading
from types import SimpleNamespace
import pytest
from cfquant.diagnostic_context import versioned_message


@pytest.mark.parametrize('side', ['sdk', 'qmt'])
def test_close_does_not_wait_for_space_in_a_full_receive_queue(side):
    from cfquant.client import SocketRpcClient
    from cfquant.qmt_bridge import CfquantQmtBridge
    received = queue.Queue(maxsize=1)
    received.put('pending')
    closed = threading.Event()
    transport = SimpleNamespace(Q=received, close=closed.set)
    if side == 'sdk':
        client = SocketRpcClient()
        client._tx, client._started = transport, True
    else:
        client = CfquantQmtBridge.__new__(CfquantQmtBridge)
        client.tx, client._quote_bridge = transport, None
        client.subscriptions, client.client_subscriptions = {}, {}
        client._log = lambda message: None
    worker = threading.Thread(target=client.close, daemon=True)
    worker.start()
    try:
        worker.join(1)
        assert not worker.is_alive(), 'close waited for a stopped queue consumer'
        assert closed.is_set()
    finally:
        try:
            received.get_nowait()
        except queue.Empty:
            pass
        worker.join(2)

def test_cleanup_after_market_run_does_not_reconnect(monkeypatch):
    from cfquant import xtdata
    removed = []
    client = SimpleNamespace(_closed=True, remove_callback=lambda *args: removed.append(args),
                             request=lambda *args: pytest.fail('reconnected during cleanup'))
    monkeypatch.setattr(xtdata, 'get_client', lambda: client)
    callback = lambda data: None
    monkeypatch.setattr(xtdata, '_subscription_callbacks', {42: ('quote:42', callback)})
    assert xtdata.unsubscribe_quote(42) is False
    assert not xtdata._subscription_callbacks
    assert removed == [('quote:42', callback)]


def test_trader_cleanup_does_not_reconnect_closed_rpc(monkeypatch):
    from cfquant.xttrader import XtQuantTrader
    trader = XtQuantTrader()
    closed = []
    trader._clients[trader.bridge_id] = SimpleNamespace(_closed=True, close=lambda: closed.append(True))
    trader._subscribed_accounts['test'] = {'account_id': 'TEST', 'account_type': 'STOCK'}
    monkeypatch.setattr(trader, '_trade_request', lambda *args, **kwargs: pytest.fail('reconnected'))
    trader.stop()
    assert closed == [True]


@pytest.mark.parametrize('stage', ['start_tx', 'start_txg'])
def test_interrupted_rpc_start_closes_partial_transport(stage):
    from cfquant.client import SocketRpcClient
    closed = []
    def interrupt(*args):
        raise KeyboardInterrupt()
    tx = SimpleNamespace(Q=queue.Queue(), start_tx=lambda: None, start_txg=lambda *args: None,
                         close=lambda: closed.append(True))
    setattr(tx, stage, interrupt)
    client = SocketRpcClient()
    client._transport_factory = lambda: lambda *args: tx
    with pytest.raises(KeyboardInterrupt):
        client.start()
    assert closed == [True]
    assert client._closed and client._tx is None


def test_sdk_close_cancels_startup_without_waiting_for_start_lock():
    from cfquant.client import SocketRpcClient, CfquantError
    entered, cancelled = threading.Event(), threading.Event()

    class ConnectingTx:
        Q = queue.Queue()
        run_on = True
        def start_tx(self):
            entered.set()
            assert cancelled.wait(3), 'close was blocked by the startup lock'
            return {'code': -1, 'msg': 'closed'}
        def close(self):
            self.run_on = False
            cancelled.set()

    client = SocketRpcClient()
    client._transport_factory = lambda: lambda *args: ConnectingTx()
    errors = []
    def start():
        try:
            client.start()
        except CfquantError as error:
            errors.append(str(error))
    worker = threading.Thread(target=start)
    worker.start()
    try:
        assert entered.wait(2)
        client.close()
        worker.join(1)
        assert not worker.is_alive()
        assert errors == [versioned_message('closed')]
        assert client._closed
    finally:
        cancelled.set()
        worker.join(2)
