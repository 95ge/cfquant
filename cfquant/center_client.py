"""SDK requests through the independent center, account callbacks through A TCP."""
import threading

from .client import ChannelRpcClient
from .bridge_center import CENTER_CHANNEL
from .market_channel import ChannelSubscription


class CenterRpcClient(ChannelRpcClient):
    def __init__(self, request_channel=None, registry=None, **kwargs):
        self.bridge_request_channel = ('trade' if str(request_channel).endswith('.trade.request') else
                                       'normal' if str(request_channel).endswith('.normal.request') else request_channel)
        self.registry = registry or {}
        self._account_channels = {}
        self._account_lock = threading.RLock()
        self._query_clients = {}
        super().__init__(request_channel=self.registry.get('center_request_channel') or CENTER_CHANNEL,
                         registry=self.registry or {'center_request_channel': CENTER_CHANNEL}, **kwargs)

    def request(self, action, params=None, timeout=None, request_channel=None, response_meta=None):
        params = dict(params or {})
        channel = request_channel or self.bridge_request_channel
        if channel:
            params['_center_request_channel'] = channel
        # Market snapshots/history never share the trading reply socket.
        if action.startswith(('xtdata.get_', 'xtdata.download_')):
            from .client import SocketRpcClient
            lane = 'bulk' if action.startswith('xtdata.download_') or any(
                name in action for name in ('market_data', 'financial_data', 'history')) else 'query'
            with self._account_lock:
                client = self._query_clients.get(lane)
                if client is None:
                    client = self._query_clients[lane] = SocketRpcClient(host=self.host, port=self.port,
                        token=self.token, timeout=self.timeout, request_channel=self.request_channel,
                        client_id=self.client_id + '.' + lane)
                    client.add_callback('__event__', self._dispatch_event)
            return client.request(action, params, timeout=timeout, response_meta=response_meta)
        if action in ('xttrader.subscribe', 'xttrader.unsubscribe', 'cfquant.account_subscription_status'):
            route = super().request('cfquant.center.route', dict(params, action=action), timeout=timeout)
            # Also work with centers started before callback-owner routing was
            # fixed: the pipe normal endpoint owns native account callbacks.
            if route.get('mode') in ('ctypes', 'lite', 'lite_advanced'):
                params['_center_request_channel'] = 'normal'
            if action == 'cfquant.account_subscription_status':
                return super().request(action, params, timeout=timeout, response_meta=response_meta)
            event_channel = route['event_channel']
            with self._account_lock:
                existing = self._account_channels.get(event_channel)
                if action == 'xttrader.unsubscribe':
                    subscription = self._account_channels.pop(event_channel, None)
                elif existing is None:
                    cfg = dict(host=self.host, port=self.port, token=self.token)
                    subscription = ChannelSubscription(self._dispatch_event, channel=event_channel,
                                                       config=cfg, event=True)
                    self._account_channels[event_channel] = subscription
                else:
                    subscription = existing
            # A connection may be waiting for its handshake. close()/unsubscribe()
            # must be able to acquire the map lock and cancel that connection.
            if action == 'xttrader.unsubscribe':
                if subscription:
                    subscription.close()
                return 0
            try:
                subscription.start()
                with self._account_lock:
                    if self._account_channels.get(event_channel) is not subscription:
                        raise RuntimeError('account subscription was cancelled during startup')
            except BaseException:
                with self._account_lock:
                    if self._account_channels.get(event_channel) is subscription:
                        self._account_channels.pop(event_channel)
                subscription.close()
                raise
        return super().request(action, params, timeout=timeout, response_meta=response_meta)

    def close(self):
        with self._account_lock:
            queries = list(self._query_clients.values())
            self._query_clients.clear()
            subscriptions = list(self._account_channels.values())
            self._account_channels.clear()
        for subscription in subscriptions:
            subscription.close()
        for client in queries:
            client.close()
        super().close()

    def callback_status(self):
        result = super().callback_status()
        with self._account_lock:
            result['account_channels'] = {key: sub.status() for key, sub in self._account_channels.items()}
        return result
