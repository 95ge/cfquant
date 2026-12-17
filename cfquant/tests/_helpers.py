# -*- coding: utf-8 -*-
import json
import os
import sys
import time
import urllib.request
from pathlib import Path


PACKAGE_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = PACKAGE_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def configure_stdout():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def print_json(payload):
    print(json.dumps(payload, ensure_ascii=False, default=str), flush=True)


def parse_csv(value, default=None, upper=False):
    if value is None or value == "":
        items = list(default or [])
    else:
        items = [item.strip() for item in str(value).split(",") if item.strip()]
    if upper:
        items = [item.upper() for item in items]
    return items


def compact_value(value):
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    return str(value)[:240]


def object_to_plain(value):
    if isinstance(value, dict):
        return value
    if hasattr(value, "__dict__"):
        return dict(vars(value))
    return value


def summarize(value, sample_size=2):
    if value is None:
        return {"type": "None", "empty": True}
    shape = getattr(value, "shape", None)
    if shape is not None:
        info = {
            "type": type(value).__name__,
            "shape": list(shape),
        }
        columns = getattr(value, "columns", None)
        if columns is not None:
            info["columns"] = [str(item) for item in list(columns)[:20]]
        try:
            info["head"] = str(value.head(sample_size))
        except Exception:
            info["repr"] = repr(value)[:1000]
        return info
    value = object_to_plain(value)
    if isinstance(value, dict):
        sample = {}
        for key, item in list(value.items())[:sample_size]:
            item_shape = getattr(item, "shape", None)
            if item_shape is not None:
                sample[str(key)] = summarize(item, sample_size=sample_size)
                continue
            else:
                item = object_to_plain(item)
            if isinstance(item, dict):
                sample[str(key)] = {
                    "type": "dict",
                    "len": len(item),
                    "keys": [str(k) for k in list(item.keys())[:12]],
                }
            elif isinstance(item, list):
                sample[str(key)] = {
                    "type": "list",
                    "len": len(item),
                    "sample": [compact_value(object_to_plain(x)) for x in item[:1]],
                }
            else:
                sample[str(key)] = compact_value(item)
        return {
            "type": "dict",
            "len": len(value),
            "keys": [str(k) for k in list(value.keys())[:20]],
            "sample": sample,
        }
    if isinstance(value, list):
        sample = []
        for item in value[:sample_size]:
            item = object_to_plain(item)
            if isinstance(item, dict):
                sample.append({
                    "type": "dict",
                    "len": len(item),
                    "keys": [str(k) for k in list(item.keys())[:12]],
                    "sample": {
                        str(k): compact_value(v)
                        for k, v in list(item.items())[:8]
                    },
                })
            else:
                sample.append(compact_value(item))
        return {
            "type": "list",
            "len": len(value),
            "sample": sample,
        }
    return {
        "type": type(value).__name__,
        "repr": repr(value)[:1000],
    }


def emit_call(name, func, example=None):
    # 每个调用示例都独立计时并捕获异常，便于一次运行看到多项接口的可用情况。
    started = time.perf_counter()
    try:
        result = func()
        payload = {
            "case": name,
            "ok": True,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            "summary": summarize(result),
        }
        if example:
            payload["example"] = example
        print_json(payload)
        return result
    except Exception as error:
        payload = {
            "case": name,
            "ok": False,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            "error_type": type(error).__name__,
            "error": str(error),
        }
        if example:
            payload["example"] = example
        print_json(payload)
        return None


def emit_skip(name, reason, example=None):
    # 需要依赖用户输入或现场数据的示例，条件不足时用 skipped 标记说明原因。
    payload = {
        "case": name,
        "ok": False,
        "skipped": True,
        "reason": reason,
    }
    if example:
        payload["example"] = example
    print_json(payload)
    return None


def _internal_api_key_paths():
    configured_file = str(os.environ.get("CFQUANT_INTERNAL_API_KEY_FILE") or "").strip()
    if configured_file:
        yield Path(configured_file).expanduser()
    runtime_dir = str(os.environ.get("CFQUANT_RUNTIME_DIR") or "").strip()
    if runtime_dir:
        yield Path(runtime_dir).expanduser() / "config" / "cfquant_internal_api_key"
    state_dir = str(os.environ.get("CFQUANT_HOME") or os.environ.get("CFQUANT_STATE_DIR") or "").strip()
    if state_dir:
        yield Path(state_dir).expanduser() / "runtime" / "config" / "cfquant_internal_api_key"
    yield PROJECT_ROOT / "runtime" / "config" / "cfquant_internal_api_key"


def read_internal_api_key():
    configured = str(os.environ.get("CFQUANT_INTERNAL_API_KEY") or "").strip()
    if configured:
        return configured
    seen = set()
    for path in _internal_api_key_paths():
        path = path.resolve()
        if path in seen:
            continue
        seen.add(path)
        try:
            value = path.read_text(encoding="ascii").strip()
        except (OSError, UnicodeError):
            continue
        if value:
            return value
    return ""


def discover_data_provider_route(timeout=1.5):
    """Read the active quote route from the allowlisted Web internal API."""
    api_key = read_internal_api_key()
    if not api_key:
        return {}
    base_url = str(os.environ.get("CFQUANT_WEB_INTERNAL_URL") or "").strip().rstrip("/")
    if not base_url:
        port = str(os.environ.get("CFQUANT_WEB_PORT") or "8765").strip()
        base_url = "http://127.0.0.1:%s" % port
    request = urllib.request.Request(
        base_url + "/api/internal/runtime-route",
        headers={"X-CFQuant-Internal-Key": api_key},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=max(0.2, float(timeout))) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception:
        return {}
    route = payload.get("data") if isinstance(payload, dict) and payload.get("ok") else None
    return route if isinstance(route, dict) else {}


def configure_cfquant(config):
    from cfquant import configure

    configure(
        transport=config.transport,
        bridge_id=config.bridge_id,
        timeout=config.timeout,
    )


def _account_config_paths():
    configured = str(os.environ.get("CFQUANT_WEB_CONFIG_FILE") or "").strip()
    if configured:
        return [Path(configured).expanduser()]
    paths = []
    runtime = str(os.environ.get("CFQUANT_RUNTIME_DIR") or "").strip()
    state = str(os.environ.get("CFQUANT_HOME") or os.environ.get("CFQUANT_STATE_DIR") or "").strip()
    if runtime:
        paths.append(Path(runtime).expanduser() / "config" / "cfquant_web_config.json")
    if state:
        paths.append(Path(state).expanduser() / "runtime" / "config" / "cfquant_web_config.json")
    for root in (PROJECT_ROOT, Path.cwd()):
        paths.append(root / "runtime" / "config" / "cfquant_web_config.json")
        paths.append(root / "cfquant_web_config.json")
    return paths


def _read_account_config(config_file=None):
    paths = [Path(config_file).expanduser()] if config_file else _account_config_paths()
    for path in paths:
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            continue
        except (OSError, ValueError) as error:
            raise ValueError("无法读取账号绑定配置：%s" % path) from error
        if not isinstance(data, dict):
            raise ValueError("账号绑定配置必须是 JSON 对象：%s" % path)
        return data
    return {}


def normalize_account_type(value):
    from cfquant.xtconstant import ACCOUNT_TYPE_DICT
    from cfquant.xttrader import _account_type_name

    if value is None or str(value).strip().upper() in ("", "AUTO"):
        return ""
    # 先转字符串，避免未知整数被 SDK 的兼容逻辑回退为 STOCK。
    name = _account_type_name(str(value).strip())
    if name not in ACCOUNT_TYPE_DICT.values():
        raise ValueError("不支持的账号类型：%s" % value)
    return name


def _account_rows(data):
    configs = data.get("account_configs") or data.get("account_pairs") or {}
    entries = configs.items() if isinstance(configs, dict) else (("", row) for row in configs)
    rows = []
    for key, value in entries:
        if not isinstance(value, dict):
            continue
        parts = str(value.get("account_key") or key).split(":", 2)
        bridge, kind, account_id = parts if len(parts) == 3 else ("", "", "")
        account_id = str(value.get("account_id") or account_id).strip()
        if not account_id:
            continue
        rows.append({
            "account_id": account_id,
            "account_type": value.get("account_type") or kind,
            "bridge_id": str(value.get("bridge_id") or bridge or "default").strip(),
            "account_key": str(value.get("account_key") or key),
            "enabled": value.get("enabled") is not False,
            "mode": value.get("mode", ""),
        })
    return rows


def resolve_account(account_id="", account_type="", bridge_id="", config_file=None):
    """只读解析测试账号。显式账号 > 环境变量 > 默认账号；不连接 QMT。"""
    account_id = str(account_id or "").strip() or os.environ.get("CFQUANT_ACCOUNT_ID", "").strip()
    account_type = normalize_account_type(account_type)
    bridge_id = str(bridge_id or "").strip()
    data = _read_account_config(config_file)
    rows = _account_rows(data)
    default_key = ""
    if not account_id:
        # 指定账号时不使用 default 的类型或桥接，防止串到另一个账号。
        default_key = str(data.get("default_account_key") or "").strip()
        parts = default_key.split(":", 2)
        if len(parts) == 3 and parts[2]:
            account_id = parts[2]
        else:
            default_key = ""
            account_id = str(data.get("default_account_id") or "").strip()
        if not rows and account_id:
            rows = [{
                "account_id": account_id,
                "account_type": parts[1] if default_key else data.get("default_account_type"),
                "bridge_id": parts[0] if default_key else "default",
                "account_key": default_key,
                "enabled": True,
                "mode": "",
            }]
    matches = [row for row in rows if not account_id or row["account_id"] == account_id]
    if default_key:
        matches = [row for row in matches if row["account_key"] == default_key]
        if not matches:
            raise ValueError("默认账号绑定不存在，请检查 default_account_key 或直接填写 ACCOUNT_ID")
    if bridge_id:
        matches = [row for row in matches if row["bridge_id"] == bridge_id]
    for row in matches:
        row["account_type"] = normalize_account_type(row["account_type"])
    if account_type:
        matches = [row for row in matches if row["account_type"] in ("", account_type)]
    enabled = [row for row in matches if row["enabled"]]
    if len(enabled) > 1:
        raise ValueError("资金账号对应多个绑定，请填写 ACCOUNT_TYPE 或 BRIDGE_ID 明确测试目标")
    if enabled:
        row = dict(enabled[0])
        row["account_type"] = row["account_type"] or account_type
        if not row["account_type"]:
            raise ValueError("账号绑定缺少类型，请修复绑定或填写 ACCOUNT_TYPE")
        return row
    if matches:
        raise ValueError("目标资金账号已停用，请启用该绑定后再运行测试")
    if account_id and any(row["account_id"] == account_id for row in rows):
        raise ValueError("ACCOUNT_TYPE 或 BRIDGE_ID 与资金账号绑定不一致，请留空自动识别")
    if account_id and account_type:
        return {"account_id": account_id, "account_type": account_type,
                "bridge_id": bridge_id or "default", "account_key": "", "enabled": True, "mode": ""}
    if account_id:
        raise ValueError("未找到资金账号绑定，无法识别类型；请配置 CFQUANT_WEB_CONFIG_FILE，或填写 ACCOUNT_TYPE 和 BRIDGE_ID")
    raise ValueError("无法确定测试账号，请填写 ACCOUNT_ID 或在 Web 中设置默认账号")


def resolve_account_config(config, account_id=None, config_file=None):
    row = resolve_account(
        config.account_id if account_id is None else account_id,
        config.account_type, config.bridge_id, config_file,
    )
    for name in ("account_id", "account_type", "bridge_id"):
        setattr(config, name, row[name])
    return row


def validate_order_account(account_type, order_type):
    from cfquant import xtconstant

    if (normalize_account_type(account_type) not in ("STOCK", "CREDIT")
            and order_type in (xtconstant.STOCK_BUY, xtconstant.STOCK_SELL)):
        raise ValueError("当前账号不是股票或信用类型，不能使用股票买卖参数；期货下单请在 32/33 号示例配置期货合约和 FUTURE_* 开平仓 ORDER_TYPE")


def default_account_id():
    """兼容旧调用；新示例应一次解析账号、类型和桥接。"""
    return resolve_account()["account_id"]


def close_default_client():
    try:
        from cfquant import get_client

        get_client().close()
    except Exception:
        pass
