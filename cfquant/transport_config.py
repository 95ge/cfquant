"""Upgrade saved transport settings; retired names are not runtime aliases.

Only persisted configuration readers use this module. API requests, SDK
arguments, command-line flags and the live environment accept current names.
"""
import copy
import json
import os
import tempfile


class TransportConfigMigrationError(RuntimeError):
    pass


def saved_transport_mode(value):
    return "socket" if value == "lttx" else value


def migrate_transport_config(raw):
    if not isinstance(raw, dict):
        return raw
    result = copy.deepcopy(raw)
    renamed = {
        "lttx_host": "socket_host", "lttx_port": "socket_port", "lttx_token": "socket_token",
        "CFQUANT_LTTX_HOST": "CFQUANT_SOCKET_HOST",
        "CFQUANT_LTTX_PORT": "CFQUANT_SOCKET_PORT",
        "CFQUANT_LTTX_TOKEN": "CFQUANT_SOCKET_TOKEN",
        "CFQUANT_LTTX_REGISTRY_INTERVAL_SECONDS": "CFQUANT_TCP_REGISTRY_INTERVAL_SECONDS",
        "CFQUANT_WEB_LTTX_TRADER_EVENT_DEDUPE_SECONDS": "CFQUANT_TCP_TRADER_EVENT_DEDUPE_SECONDS",
    }

    def upgrade(data):
        if isinstance(data, list):
            for item in data:
                upgrade(item)
        elif isinstance(data, dict):
            for old, new in renamed.items():
                if old in data:
                    value = data.pop(old)
                    if new not in data:
                        data[new] = value
            for key, value in list(data.items()):
                if key in ("mode", "transport_mode", "CFQUANT_WEB_TRANSPORT_MODE"):
                    data[key] = saved_transport_mode(value)
                elif key in ("socket_token", "CFQUANT_SOCKET_TOKEN") and value == "LTtx":
                    data[key] = "cfquant"
                elif key in ("transport", "CFQUANT_TRANSPORT"):
                    if value in ("web", "web_lttx", "lttx_web", "web-lttx", "lttx-web"):
                        data[key] = "center"
                    elif value == "lttx":
                        data[key] = "direct_tcp"
                upgrade(data[key])

    upgrade(result)
    return raw if result == raw else result


def load_transport_config(path):
    """Back up the original bytes and atomically persist a required migration.

    Failures propagate: continuing with an empty or silently changed account
    configuration would be worse than reporting an unwritable configuration.
    """
    path = os.path.abspath(os.fspath(path))
    with open(path, "rb") as stream:
        original = stream.read()
    raw = json.loads(original.decode("utf-8-sig"))
    updated = migrate_transport_config(raw)
    if updated is raw:
        return raw
    temporary = None
    try:
        backup_path = path + ".before-socket-config.bak"
        try:
            with open(backup_path, "xb") as backup:
                backup.write(original)
        except FileExistsError:
            pass
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", prefix=".socket-config-",
                                         suffix=".tmp", dir=os.path.dirname(path), delete=False) as stream:
            temporary = stream.name
            json.dump(updated, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        with open(path, "rb") as stream:
            if stream.read() != original:
                raise TransportConfigMigrationError("配置在迁移期间被修改，请重试")
        os.replace(temporary, path)
    except OSError as error:
        raise TransportConfigMigrationError("无法保存 TCP 配置迁移，原配置保留: %s" % error) from error
    finally:
        if temporary and os.path.exists(temporary):
            os.remove(temporary)
    return updated
