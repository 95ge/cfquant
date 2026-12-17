"""示例资金账号解析的自动化回归测试。"""

# -*- coding: utf-8 -*-
import importlib.util
import json
from pathlib import Path

import pytest

from cfquant import xtconstant
from cfquant.tests import _helpers as helpers
from cfquant.xttype import StockAccount


DIRECTORY = Path(__file__).parent
TRADING_EXAMPLES = (4, 5, 6, 7, 8, 18, 31, 32, 33)


@pytest.fixture
def bindings(monkeypatch, tmp_path):
    path = tmp_path / "accounts.json"
    monkeypatch.setenv("CFQUANT_WEB_CONFIG_FILE", str(path))
    monkeypatch.delenv("CFQUANT_ACCOUNT_ID", raising=False)

    def write(rows=None, **defaults):
        data = {"account_configs": rows or {}, **defaults}
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8-sig")
        return path

    write()
    return write


def load_example(number, monkeypatch):
    monkeypatch.syspath_prepend(str(DIRECTORY))
    spec = importlib.util.spec_from_file_location("account_example_%s" % number, next(DIRECTORY.glob("%s_*.py" % number)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "configure_stdout", lambda: None)
    return module


@pytest.mark.parametrize("kind", ["STOCK", "CREDIT", "FUTURE", "STOCK_OPTION", "FUTURE_OPTION"])
@pytest.mark.parametrize("use_key", [False, True])
def test_default_uses_bound_type_and_bridge(bindings, kind, use_key):
    key = "selected:%s:00042" % kind
    defaults = {"default_account_id": "00042", "default_account_type": "STOCK"}
    if use_key:
        defaults.update(default_account_key=key, default_account_id="stale-id")
    bindings({key: {"enabled": True}, "other:STOCK:other": {}}, **defaults)
    row = helpers.resolve_account()
    assert (row["account_id"], row["account_type"], row["bridge_id"]) == ("00042", kind, "selected")


def test_explicit_account_ignores_environment_and_broken_default(bindings, monkeypatch):
    bindings({"chosen:CREDIT:00042": {}, "other:STOCK:env": {}},
             default_account_key="invalid:FUTURE:missing", default_account_id="missing")
    monkeypatch.setenv("CFQUANT_ACCOUNT_ID", "env")
    row = helpers.resolve_account(" 00042 ")
    assert (row["account_id"], row["account_type"], row["bridge_id"]) == ("00042", "CREDIT", "chosen")


def test_environment_account_precedes_default(bindings, monkeypatch):
    bindings({"chosen:FUTURE:env": {}, "other:STOCK:default": {}}, default_account_id="default")
    monkeypatch.setenv("CFQUANT_ACCOUNT_ID", "env")
    assert helpers.resolve_account()["account_type"] == "FUTURE"


@pytest.mark.parametrize("raw,expected", [(1, "FUTURE"), (3, "CREDIT"), ("margin", "CREDIT"), ("SECURITY_ACCOUNT", "STOCK")])
def test_numeric_and_alias_types(bindings, raw, expected):
    bindings({"legacy": {"account_id": "00042", "account_type": raw, "bridge_id": "chosen"}})
    row = helpers.resolve_account("00042")
    assert row["account_type"] == expected
    assert isinstance(StockAccount(row["account_id"], row["account_type"]), StockAccount)


def test_ambiguous_account_requires_disambiguation(bindings):
    bindings({"a:STOCK:00042": {}, "b:CREDIT:00042": {}})
    with pytest.raises(ValueError, match="多个绑定"):
        helpers.resolve_account("00042")
    assert helpers.resolve_account("00042", bridge_id="b")["account_type"] == "CREDIT"
    assert helpers.resolve_account("00042", account_type="STOCK")["bridge_id"] == "a"


@pytest.mark.parametrize("selector", ["explicit", "default"])
def test_disabled_binding_cannot_fall_back_to_another_account(bindings, selector):
    bindings({"a:CREDIT:00042": {"enabled": False}, "b:STOCK:other": {}},
             default_account_key="a:CREDIT:00042")
    with pytest.raises(ValueError, match="停用"):
        helpers.resolve_account("00042" if selector == "explicit" else "")


@pytest.mark.parametrize("override", [{"account_type": "STOCK"}, {"bridge_id": "wrong"}])
def test_conflicting_override_is_rejected(bindings, override):
    bindings({"chosen:CREDIT:00042": {}})
    with pytest.raises(ValueError, match="不一致"):
        helpers.resolve_account("00042", **override)


def test_unknown_id_never_borrows_default_type(bindings):
    bindings({"default:STOCK:other": {}}, default_account_id="other")
    with pytest.raises(ValueError, match="未找到"):
        helpers.resolve_account("unknown")
    row = helpers.resolve_account("unknown", "FUTURE", "remote")
    assert (row["account_id"], row["account_type"], row["bridge_id"]) == ("unknown", "FUTURE", "remote")


def test_legacy_default_metadata_and_missing_type(bindings):
    bindings(default_account_id="00042", default_account_type="CREDIT")
    assert helpers.resolve_account()["account_type"] == "CREDIT"
    bindings(default_account_id="00042")
    with pytest.raises(ValueError, match="缺少类型"):
        helpers.resolve_account()


def test_malformed_config_does_not_fall_back(bindings):
    path = bindings()
    path.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="无法读取"):
        helpers.resolve_account("00042")


class AccountCaptured(Exception):
    pass


@pytest.mark.parametrize("number", TRADING_EXAMPLES)
@pytest.mark.parametrize("kind", ["STOCK", "CREDIT", "FUTURE"])
@pytest.mark.parametrize("selection", ["default", "constant", "argument"])
def test_examples_pass_actual_identity_to_trader(number, kind, selection, bindings, monkeypatch, tmp_path):
    key = "chosen:%s:00042" % kind
    bindings({key: {"mode": "socket"}, "other:STOCK:other": {}},
             default_account_key=key if selection == "default" else "other:STOCK:other")
    module = load_example(number, monkeypatch)
    monkeypatch.setattr(module, "ACCOUNT_ID", "00042" if selection == "constant" else "")
    if selection == "argument":
        monkeypatch.setattr(module, "ACCOUNT_ID", "other")
        monkeypatch.setenv("CFQUANT_ACCOUNT_ID", "other")
    if hasattr(module, "ROOT"):
        monkeypatch.setattr(module, "ROOT", tmp_path)
    if number == 5:
        monkeypatch.setattr(module, "CONNECT_ONLY", True)
    if number == 31:
        monkeypatch.setattr(module, "CONFIRM_SIMULATION_ACCOUNT", "00042")
        monkeypatch.setattr(module, "calc_order_price", lambda *args: (10.0, {}))
    if number in (32, 33) and kind == "FUTURE":
        monkeypatch.setattr(module, "ORDER_TYPE", xtconstant.FUTURE_OPEN_LONG)
        monkeypatch.setattr(module, "STOCK_CODE", "IF9912.IF")
    configure_name = "configure_cfquant" if hasattr(module, "configure_cfquant") else "configure"

    def configure(config=None, **kwargs):
        assert (config.bridge_id if config is not None else kwargs["bridge_id"]) == "chosen"

    monkeypatch.setattr(module, configure_name, configure)
    monkeypatch.setattr(module, "XtQuantTrader", lambda *args, **kwargs: pytest.fail("must stop before a live trader is created"))

    def capture(account_id, account_type="STOCK", bridge_id=None):
        account = StockAccount(account_id, account_type, bridge_id)
        assert account.account_id == "00042"
        assert xtconstant.ACCOUNT_TYPE_DICT[account.account_type] == kind
        assert account.bridge_id == "chosen"
        raise AccountCaptured()

    monkeypatch.setattr(module, "StockAccount", capture)
    args = ("00042",) if selection == "argument" else ()
    if number in (7, 31) and kind == "FUTURE":
        with pytest.raises(ValueError, match="开平仓"):
            module.main(*args)
    else:
        with pytest.raises(AccountCaptured):
            module.main(*args)


@pytest.mark.parametrize("number", [5, 18, 31, 32, 33])
def test_stock_order_parameters_rejected_for_futures(number, bindings, monkeypatch):
    bindings({"chosen:FUTURE:00042": {}}, default_account_id="00042")
    module = load_example(number, monkeypatch)
    monkeypatch.setattr(module, "XtQuantTrader", lambda **kwargs: pytest.fail("must not create a trader"))
    if number == 18:
        monkeypatch.setattr(module, "SKIP_ORDER", False)
        monkeypatch.setattr(module, "CONFIRM_SIMULATION", "00042")
    if number == 31:
        monkeypatch.setattr(module, "CONFIRM_SIMULATION_ACCOUNT", "00042")
    if number == 5:
        assert module.main() == 2
    else:
        with pytest.raises(ValueError, match="开平仓"):
            module.main()


def test_separate_order_account_has_its_own_type_and_bridge(bindings, monkeypatch):
    bindings({"query:STOCK:query-id": {}, "order:CREDIT:order-id": {}}, default_account_id="query-id")
    module = load_example(4, monkeypatch)
    monkeypatch.setattr(module, "ORDER_ACCOUNT_ID", "order-id")
    monkeypatch.setattr(module, "configure_cfquant", lambda config: None)
    accounts = []

    def capture(account_id, account_type, bridge_id):
        account = StockAccount(account_id, account_type, bridge_id)
        accounts.append(account)
        if len(accounts) == 2:
            raise AccountCaptured()
        return account

    monkeypatch.setattr(module, "StockAccount", capture)
    with pytest.raises(AccountCaptured):
        module.main()
    assert [(a.account_id, a.account_type, a.bridge_id) for a in accounts] == [
        ("query-id", xtconstant.STOCK_ACCOUNT, "query"),
        ("order-id", xtconstant.CREDIT_ACCOUNT, "order"),
    ]


@pytest.mark.parametrize("kind", ["STOCK", "CREDIT", "FUTURE"])
def test_queries_and_credit_selection_use_resolved_account(kind, bindings, monkeypatch):
    bindings({"chosen:%s:00042" % kind: {}}, default_account_id="00042")
    module = load_example(4, monkeypatch)
    monkeypatch.setattr(module, "configure_cfquant", lambda config: None)
    monkeypatch.setattr(module, "close_trade_client", lambda: None)
    calls = []

    class FakeTrader:
        def __init__(self, account):
            assert (account.account_id, account.bridge_id) == ("00042", "chosen")
            assert xtconstant.ACCOUNT_TYPE_DICT[account.account_type] == kind

        def connect(self):
            return 0

        def disconnect(self):
            pass

        def __getattr__(self, name):
            assert name.startswith("query_")

            def query(*args, **kwargs):
                calls.append(name)
                if args and isinstance(args[0], StockAccount):
                    assert xtconstant.ACCOUNT_TYPE_DICT[args[0].account_type] == kind
                return []

            return query

    monkeypatch.setattr(module, "XtQuantTrader", FakeTrader)
    assert module.main() == 0
    assert "query_stock_asset" in calls and "query_stock_orders" in calls
    assert ("query_credit_subjects" in calls) == (kind == "CREDIT")


@pytest.mark.parametrize("confirmation", ["", "other"])
def test_batch_requires_confirmation_of_resolved_account(confirmation, bindings, monkeypatch):
    bindings({"chosen:CREDIT:00042": {}}, default_account_id="00042")
    module = load_example(31, monkeypatch)
    monkeypatch.setattr(module, "CONFIRM_SIMULATION_ACCOUNT", confirmation)
    monkeypatch.setattr(module, "configure", lambda **kwargs: pytest.fail("unconfirmed account must not connect"))
    with pytest.raises(ValueError, match="实际解析"):
        module.main()


def test_unrelated_invalid_binding_does_not_block_explicit_account(bindings):
    bindings({"a:CREDIT:00042": {}, "b:INVALID:other": {}}, default_account_id="other")
    assert helpers.resolve_account("00042")["account_type"] == "CREDIT"


@pytest.mark.parametrize("config_name", ["account_configs", "account_pairs"])
def test_list_bindings_and_explicit_config_file(config_name, bindings, monkeypatch, tmp_path):
    bindings({"other:STOCK:other": {}}, default_account_id="other")
    override = tmp_path / "override.json"
    override.write_text(json.dumps({config_name: [
        {"account_id": "00042", "account_type": "CREDIT", "bridge_id": "chosen"},
    ]}), encoding="utf-8")
    row = helpers.resolve_account("00042", config_file=override)
    assert (row["account_type"], row["bridge_id"]) == ("CREDIT", "chosen")
