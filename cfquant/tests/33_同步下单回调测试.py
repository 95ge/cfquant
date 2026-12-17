# -*- coding: utf-8 -*-
"""测试同步下单返回值与委托回调是否一致。

运行：python -X utf8 "cfquant/tests/33_同步下单回调测试.py"
"""

import json
import sys
import threading
import time
import uuid

from _helpers import PROJECT_ROOT, configure_stdout, resolve_account, validate_order_account
from cfquant import configure, xtconstant
from cfquant.xttrader import XtQuantTrader, XtQuantTraderCallback
from cfquant.xttype import StockAccount


# ======================== 用户配置区 ========================
ACCOUNT_ID = ""           # 优先使用此账号；留空读取环境变量或 Web 默认账号
ACCOUNT_TYPE = ""         # 留空自动识别实际类型
CONFIG_FILE = None        # None 使用环境变量或本机默认配置路径
BRIDGE_ID = ""            # 留空从资金账号绑定自动识别
TRANSPORT = "auto"
STOCK_CODE = "000001.SZ"
ORDER_TYPE = xtconstant.STOCK_BUY  # 期货须同时配置期货合约及 FUTURE_* 开平仓类型
ORDER_VOLUME = 100
PRICE_TYPE = xtconstant.FIX_PRICE
PRICE = 10.0
REQUEST_TIMEOUT = 15.0
CALLBACK_TIMEOUT = 30.0
STRATEGY_NAME = "cfquant_sync33"


def emit(event, **fields):
    print(json.dumps({"event": event, **fields}, ensure_ascii=False, default=str), flush=True)


def value_of(value, *names):
    for name in names:
        item = value.get(name) if isinstance(value, dict) else getattr(value, name, None)
        if item not in (None, ""):
            return item
    return None


def plain(value):
    return dict(value) if isinstance(value, dict) else dict(vars(value))


def load_account(account_id=None):
    return resolve_account(ACCOUNT_ID if account_id is None else account_id, ACCOUNT_TYPE, BRIDGE_ID, CONFIG_FILE)


class Callback(XtQuantTraderCallback):
    def __init__(self):
        self.lock = threading.Lock()
        self.orders = []
        self.trades = []
        self.errors = []

    def on_stock_order(self, order):
        row = plain(order)
        with self.lock:
            self.orders.append(row)
        emit("委托回调", order_id=value_of(row, "order_id", "m_nRef", "m_nOrderID"),
             order_remark=value_of(row, "order_remark", "m_strRemark", "m_strOrderRemark"),
             order_status=value_of(row, "order_status", "m_nOrderStatus", "m_nOrderState"))

    def on_stock_trade(self, trade):
        row = plain(trade)
        with self.lock:
            self.trades.append(row)
        emit("成交回调", order_id=value_of(row, "order_id", "m_nRef", "m_nOrderID"),
             traded_volume=value_of(row, "traded_volume", "volume", "m_nVolume"))

    def on_order_error(self, error):
        row = plain(error)
        with self.lock:
            self.errors.append(row)
        emit("下单错误回调", **row)

    def snapshot(self):
        with self.lock:
            return list(self.orders), list(self.trades), list(self.errors)


def main(account_id=None):
    configure_stdout()
    account_row = load_account(account_id)
    validate_order_account(account_row["account_type"], ORDER_TYPE)
    account_id = str(account_row["account_id"])
    remark = "sync33_%s" % uuid.uuid4().hex[:10]
    emit("测试配置", account_id=account_id, account_type=account_row.get("account_type"),
         stock_code=STOCK_CODE, volume=ORDER_VOLUME, price=PRICE, order_remark=remark)

    configure(transport=TRANSPORT, bridge_id=account_row["bridge_id"], timeout=REQUEST_TIMEOUT)
    account = StockAccount(account_id, account_row["account_type"], account_row["bridge_id"])
    callback = Callback()
    trader = XtQuantTrader(callback=callback, account=account)
    trader.set_timeout(REQUEST_TIMEOUT)
    order_id = -1
    try:
        trader.start()
        if trader.connect() != 0:
            raise RuntimeError("交易连接失败")
        if trader.subscribe(account) != 0:
            raise RuntimeError("账号订阅失败")

        order_id = trader.order_stock(
            account, STOCK_CODE, ORDER_TYPE, ORDER_VOLUME,
            PRICE_TYPE, PRICE, STRATEGY_NAME, remark,
        )
        emit("同步下单返回", order_id=order_id,
             accepted=order_id not in (None, -1, "-1"))

        deadline = time.time() + CALLBACK_TIMEOUT
        matched = None
        while time.time() < deadline:
            orders, _, _ = callback.snapshot()
            for order in orders:
                callback_id = value_of(order, "order_id", "m_nRef", "m_nOrderID", "m_strOrderRef")
                callback_remark = value_of(order, "order_remark", "m_strRemark", "m_strOrderRemark")
                if (order_id not in (None, -1, "-1") and str(callback_id) == str(order_id)) or callback_remark == remark:
                    matched = order
                    break
            if matched is not None:
                break
            time.sleep(0.1)
    finally:
        orders, trades, errors = callback.snapshot()
        matched = matched if "matched" in locals() else None
        summary = {
            "order_id": order_id,
            "order_returned": order_id not in (None, -1, "-1"),
            "order_callback_count": len(orders),
            "matched_order_callback": matched is not None,
            "trade_callback_count": len(trades),
            "order_error_count": len(errors),
            "order_remark": remark,
        }
        report_path = PROJECT_ROOT / "log" / ("sync33_%s.json" % uuid.uuid4().hex[:10])
        report_path.write_text(json.dumps({"summary": summary, "orders": orders,
                                           "trades": trades, "errors": errors},
                                          ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        emit("测试汇总", **summary, report=str(report_path))
        trader.stop()
    return 0 if summary["order_returned"] and summary["matched_order_callback"] else 1


if __name__ == "__main__":
    sys.exit(main())
