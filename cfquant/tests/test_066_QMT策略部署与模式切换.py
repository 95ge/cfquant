"""QMT策略部署与模式切换的自动化回归测试。"""

import ast
import copy
import json
from pathlib import Path
import threading
import time
import tokenize
from xml.dom import minidom

import pytest

from cfquant.qmt_strategy_deploy import (
    QmtStrategyManager, _account_binding, _atomic_write, _read_document,
    _write_json, _resolve_account_binding, account_qmt_roots, managed_source, normalize_strategy_settings,
    normalize_strategy_mode,
    entry_script_for_mode, read_entry_source,
    _strategy_slot_name,
)
from cfquant.qmt_strategy_package import _cipher, build_package
from cfquant.qmt_strategy_runtime import _CqStrategyLease


SCRIPTS = Path(__file__).resolve().parents[2] / "qmt_scripts"
ACCOUNT = "1000000001"
ACCOUNT_KEY = "3____101____201____49____%s____" % ACCOUNT


@pytest.mark.parametrize("value, expected", [("extreme", "lite"), ("ultimate", "lite"), ("pipe", "ctypes"), ("socket", "socket")])
def test_strategy_mode_aliases_are_canonical(value, expected):
    assert normalize_strategy_mode(value) == expected


def test_lite_entry_mapping_rejects_generic_source(tmp_path):
    assert entry_script_for_mode("extreme") == "CFQUANT_LITE.py"
    source = tmp_path / "CFQUANT_LITE.py"
    source.write_text("from cfquant import __version__\n", encoding="utf-8")
    with pytest.raises(ValueError, match="通用模式代码"):
        read_entry_source(source)


def test_strategy_name_contains_mode_and_shortens_long_account():
    name = _strategy_slot_name("ACCOUNT-12345678901234567890", "lite")
    assert name == "CFQ_67890_LITE"


@pytest.fixture
def deployment(tmp_path):
    root = tmp_path / "QMT"
    for directory in ("bin.x64", "config", "formulas", "python"):
        (root / directory).mkdir(parents=True)
    (root / "bin.x64" / "XtItClient.exe").write_bytes(b"test-only")
    config = root / "config" / "indexUserConfig.xml"
    config.write_text('''<?xml version="1.0" encoding="utf-8"?>
<ICUserConfigFile><other custom="preserved"/><!--keep--><FormulaCatalog/>
<strategyTrade><item id="7" name="CFQUANT_CTYPE_ALL_LOWLAT" account="%s"
 accountType="3" m_strAccountKey="%s" eStrategyType="4" strategymall="0"
 startupAutorun="1" runMode="1" vendorField="preserved"/>
<item id="8" name="USER_STRATEGY" account="%s" accountType="3"
 m_strAccountKey="%s" startupAutorun="1" runMode="1"/>
<item id="9" name="CFQUANT_LITE" account="2000000002" startupAutorun="1"/>
</strategyTrade></ICUserConfigFile>''' % (ACCOUNT, ACCOUNT_KEY, ACCOUNT, ACCOUNT_KEY), encoding="utf-8")
    running = [False]
    manager = QmtStrategyManager(tmp_path / "jobs.json", SCRIPTS, lambda root: running[0])
    row = {"account_key": "bridge:CREDIT:" + ACCOUNT, "account_id": ACCOUNT,
           "account_type": "CREDIT", "bridge_id": "bridge", "mode": "ctypes", "enabled": True,
           "qmt_dir": str(root / "bin.x64"),
           "qmt_strategy": {"enabled": True, "live": False, "autorun": False}}
    identity = {"account_id": ACCOUNT, "account_type": "CREDIT", "bridge_id": "bridge",
                "channels": {"normal": "test_normal", "trade": "test_trade", "callback": "test_callback"},
                "pipe_name": "test-only"}
    identity_path = root / "bin.x64" / "cfquant_bridge_config.json"
    _write_json(identity_path, identity)
    infos = [{"written": True, "core_dir": str(root / "bin.x64"),
              "path": str(identity_path), "qmt_role": "normal"}]
    return manager, row, infos, running, root


def finish_import(manager, root):
    document, _ = _read_document(root / "config" / "indexUserConfig.xml")
    catalog = document.getElementsByTagName("FormulaCatalog")[0]
    for job in manager.jobs.values():
        for role in job["roles"]:
            entry = document.createElement("catalog")
            entry.setAttribute("name", role["name"])
            catalog.appendChild(entry)
            (root / "python" / (role["name"] + ".py")).write_bytes(b"QMT proprietary container")
            (root / "formulas" / (role["name"] + ".rzrk")).unlink(missing_ok=True)
    (root / "config" / "indexUserConfig.xml").write_bytes(document.toxml(encoding="utf-8"))


def models(root):
    document, _ = _read_document(root / "config" / "indexUserConfig.xml")
    return {item.getAttribute("name"): item for item in document.getElementsByTagName("item")}


def test_import_is_resumable_and_not_confused_with_queue_consumption(deployment):
    manager, row, infos, running, root = deployment
    original = (root / "config" / "indexUserConfig.xml").read_bytes()
    running[0] = True
    status = manager.configure(row, infos)
    assert status["targets"][0]["state"] == "waiting_exit"
    assert (root / "config" / "indexUserConfig.xml").read_bytes() == original
    assert not list((root / "formulas").glob("*.rzrk"))
    running[0] = False
    manager.process_once()
    assert manager.status(row["account_key"])["targets"][0]["state"] == "waiting_import"
    assert models(root)["CFQUANT_CTYPE_ALL_LOWLAT"].getAttribute("startupAutorun") == "0"
    assert models(root)["USER_STRATEGY"].getAttribute("startupAutorun") == "1"
    assert models(root)["CFQUANT_LITE"].getAttribute("startupAutorun") == "1"
    assert next((root / "cfquant_managed" / "backups").glob("*.xml")).read_bytes() == original
    manager = QmtStrategyManager(manager.path, SCRIPTS, lambda root: running[0])
    queued = next((root / "formulas").glob("*.rzrk"))
    queued.unlink()
    running[0] = True
    manager.process_once()
    assert manager.status(row["account_key"])["targets"][0]["state"] == "waiting_manual_start"
    running[0] = False
    manager.process_once()
    assert manager.status(row["account_key"])["targets"][0]["state"] == "error"
    manager.configure(row, infos)
    assert queued.is_file()


def test_restart_prepares_replacement_before_background_worker_runs(deployment):
    manager, row, infos, running, root = deployment
    manager.configure(row, infos)
    finish_import(manager, root)
    manager.process_once()
    previous = copy.deepcopy(next(iter(manager.jobs.values())))
    _write_json(previous["roles"][0]["runtime_status_path"], {
        "state": "stopped", "generation": previous["generation"], "updated_at": time.time(),
    })
    running[0] = True
    manager.configure(row, infos, force=True)
    key, job = next(iter(manager.jobs.items()))
    role = job["roles"][0]
    assert job["state"] == "waiting_exit" and role["reimport_required"]
    other = {"root": str(root.parent / "other"), "state": "waiting_exit", "enabled": True}
    manager.jobs["other-terminal"] = copy.deepcopy(other)

    # This runs synchronously in the gap between confirmed exit and launch.
    running[0] = False
    manager.prepare_for_start(root / "bin.x64")
    assert job["state"] == "waiting_import"
    assert role["model_prepared"] and not role["reimport_required"]
    assert (root / "formulas" / (role["name"] + ".rzrk")).read_bytes() == Path(role["package_path"]).read_bytes()
    assert not (root / "python" / (role["name"] + ".py")).exists()
    assert manager.jobs["other-terminal"] == other
    persisted = json.loads(manager.path.read_text(encoding="utf-8"))["jobs"][key]
    assert persisted["roles"][0]["model_prepared"]

    # Retain the old generation until the replacement actually reports online.
    assert job["control_generation"] == previous["generation"]
    _write_json(role["runtime_status_path"], {
        "state": "running", "generation": job["generation"], "updated_at": time.time(),
    })
    running[0] = True
    manager._observe_runtime(job)
    assert job["state"] == "running" and not job.get("control_generation")


def test_start_preparation_requeues_consumed_managed_import(deployment):
    manager, row, infos, running, root = deployment
    manager.configure(row, infos)
    job = next(iter(manager.jobs.values()))
    role = job["roles"][0]
    queue = root / "formulas" / (role["name"] + ".rzrk")
    assert queue.is_file()

    # QMT may consume the queue before it writes the catalog/container.  The
    # next Web startup must regenerate it after the terminal has stopped.
    queue.unlink()
    role["queued"] = True
    manager._state(job, "error", "consumed without registration")
    manager.prepare_for_start(root / "bin.x64")

    assert queue.is_file()
    assert job["state"] == "waiting_import"


def test_start_preparation_refuses_running_terminal_without_writes(deployment):
    manager, row, infos, running, root = deployment
    running[0] = True
    manager.configure(row, infos)
    config = root / "config" / "indexUserConfig.xml"
    original = config.read_bytes()
    with pytest.raises(RuntimeError, match="尚未完全退出"):
        manager.prepare_for_start(root)
    assert config.read_bytes() == original
    assert not list((root / "formulas").glob("*.rzrk"))


def test_start_preparation_reports_deployment_error_and_keeps_pending_job(deployment, monkeypatch):
    manager, row, infos, running, root = deployment
    running[0] = True
    manager.configure(row, infos)
    running[0] = False
    advance = manager._advance
    def fail(job):
        raise OSError("fixture write failure")
    monkeypatch.setattr(manager, "_advance", fail)
    with pytest.raises(OSError, match="fixture write failure"):
        manager.prepare_for_start(root)
    job = next(iter(json.loads(manager.path.read_text(encoding="utf-8"))["jobs"].values()))
    assert job["state"] == "error" and job["roles"][0]["reimport_required"]
    assert job["deploy_retry_count"] == 1
    monkeypatch.setattr(manager, "_advance", advance)
    next(iter(manager.jobs.values()))["deploy_retry_after"] = 0
    manager.prepare_for_start(root)
    assert next(iter(manager.jobs.values()))["state"] == "waiting_import"


def test_managed_name_conflict_is_replaced_from_stale_deployment(deployment):
    manager, row, infos, running, root = deployment
    manager.configure(row, infos)
    manager.process_once()
    job = next(iter(manager.jobs.values()))
    role = job["roles"][0]
    name = role["name"]
    # Simulate a stale container copied from another QMT host while the
    # current job is waiting for import.
    role["queued"] = False
    (root / "python" / (name + ".py")).write_bytes(b"stale-container")
    manager.process_once()
    assert job["state"] == "waiting_import"
    assert not (root / "python" / (name + ".py")).exists()
    assert (root / "formulas" / (name + ".rzrk")).is_file()


def test_model_configuration_preserves_account_and_is_idempotent(deployment):
    manager, row, infos, running, root = deployment
    row["qmt_strategy"].update(live=True, autorun=True)
    manager.configure(row, infos)
    finish_import(manager, root)
    manager.process_once()
    job = next(iter(manager.jobs.values()))
    model = models(root)[job["roles"][0]["name"]]
    assert job["state"] == "configured"
    assert model.getAttribute("id") == "10"
    assert model.getAttribute("account") == ACCOUNT
    assert model.getAttribute("accountType") == "3"
    assert model.getAttribute("m_strAccountKey") == ACCOUNT_KEY
    assert model.getAttribute("runMode") == model.getAttribute("startupAutorun") == "1"
    assert model.getAttribute("vendorField") == "preserved"
    assert json.loads(model.getAttribute("FromulaExpandData")) == {
        "m_qsFormula": model.getAttribute("name"), "m_qsAccount": ACCOUNT, "variableSize": "0"}
    original = (root / "config" / "indexUserConfig.xml").read_bytes()
    manager.configure(row, infos)
    assert (root / "config" / "indexUserConfig.xml").read_bytes() == original
    assert len(models(root)) == 4
    assert b"<!--keep-->" in original and b'custom="preserved"' in original


def test_same_mode_reuses_model_name_when_deployment_fingerprint_changes(deployment):
    manager, row, infos, running, root = deployment
    manager.configure(row, infos)
    finish_import(manager, root)
    manager.process_once()
    first = copy.deepcopy(next(iter(manager.jobs.values())))
    name = first["roles"][0]["name"]
    assert first["state"] == "configured"

    identity_path = Path(infos[0]["path"])
    identity = json.loads(identity_path.read_text(encoding="utf-8"))
    identity["bridge_id"] = "bridge-updated"
    _write_json(identity_path, identity)

    manager.configure(row, infos)
    second = next(iter(manager.jobs.values()))
    role = second["roles"][0]
    assert second["generation"] != first["generation"]
    assert role["name"] == name
    assert second["retired"] == []
    assert (root / "formulas" / (name + ".rzrk")).is_file()
    assert not (root / "python" / (name + ".py")).exists()
    assert name not in {
        item.getAttribute("name")
        for group in _read_document(root / "config" / "indexUserConfig.xml")[0].getElementsByTagName("FormulaCatalog")
        for item in group.getElementsByTagName("catalog")
    }
    assert len(models(root)) == 4


def test_same_mode_reimport_accepts_old_container_until_new_container_starts(deployment):
    manager, row, infos, running, root = deployment
    manager.configure(row, infos)
    finish_import(manager, root)
    manager.process_once()
    first = copy.deepcopy(next(iter(manager.jobs.values())))
    first_generation = first["generation"]
    name = first["roles"][0]["name"]

    identity_path = Path(infos[0]["path"])
    identity = json.loads(identity_path.read_text(encoding="utf-8"))
    identity["bridge_id"] = "bridge-reimport"
    _write_json(identity_path, identity)
    manager.configure(row, infos)

    second = next(iter(manager.jobs.values()))
    second_generation = second["generation"]
    control = json.loads(Path(second["control_path"]).read_text(encoding="utf-8"))
    assert second_generation != first_generation
    assert control["generation"] == first_generation
    assert control["accepted_generations"] == [second_generation]

    # An old QMT container only checks desired.generation and must remain valid.
    old_descriptor = {
        "control_path": second["control_path"],
        "lease_dir": str(root / "cfquant_managed" / next(iter(manager.jobs)) / "leases"),
        "generation": first_generation,
        "role": "normal",
        "mode": "ctypes",
    }
    old_lease = _CqStrategyLease(old_descriptor).acquire()
    old_lease.close()

    running[0] = True
    role = second["roles"][0]
    _write_json(role["runtime_status_path"], {
        "state": "running", "generation": second_generation, "updated_at": time.time(),
    })
    manager.process_once()
    control = json.loads(Path(second["control_path"]).read_text(encoding="utf-8"))
    assert control["generation"] == second_generation
    assert "accepted_generations" not in control
    assert second.get("control_generation") is None
    assert second.get("accepted_generations") is None
    assert second["state"] == "running"
    assert role["name"] == name


def test_reconcile_recovers_stale_same_name_generation(deployment):
    manager, row, infos, running, root = deployment
    manager.configure(row, infos)
    finish_import(manager, root)
    manager.process_once()
    job = next(iter(manager.jobs.values()))
    old_generation = job["generation"]
    job["generation"] = "replacement-generation"
    job["state"] = "error"
    job["error"] = ""
    role = job["roles"][0]
    _write_json(role["runtime_status_path"], {
        "state": "running", "generation": old_generation, "updated_at": time.time(),
    })

    manager.reconcile({row["account_key"]: row})
    control = json.loads(Path(job["control_path"]).read_text(encoding="utf-8"))
    assert job["state"] == "waiting_exit"
    assert control["generation"] == old_generation
    assert control["accepted_generations"] == ["replacement-generation"]
    assert role["reimport_required"] is True


def test_switch_and_delete_revoke_old_generation_and_disable_its_model(deployment):
    manager, row, infos, running, root = deployment
    row["qmt_strategy"].update(autorun=True)
    manager.configure(row, infos)
    finish_import(manager, root)
    manager.process_once()
    old = copy.deepcopy(next(iter(manager.jobs.values())))
    row["mode"] = "lite"
    running[0] = True
    manager.configure(row, infos)
    new = next(iter(manager.jobs.values()))
    assert old["generation"] != new["generation"]
    assert old["roles"][0]["name"] != new["roles"][0]["name"]
    assert old["roles"][0]["name"].endswith("_CTYPES")
    assert new["roles"][0]["name"].endswith("_LITE")
    assert json.loads(Path(old["control_path"]).read_text())["mode"] == "lite"
    running[0] = False
    manager.process_once()
    assert models(root)[new["roles"][0]["name"]].getAttribute("startupAutorun") == "1"
    manager.reconcile({})
    assert json.loads(Path(new["control_path"]).read_text())["enabled"] is False
    manager.process_once()
    assert new["state"] == "disabled"
    assert not list((root / "formulas").glob("*.rzrk"))


@pytest.mark.parametrize("mode", ["ctypes", "lite", "socket"])
def test_force_save_reimports_unchanged_selected_mode(mode, deployment):
    manager, row, infos, running, root = deployment
    row["mode"] = mode
    manager.configure(row, infos)
    finish_import(manager, root)
    manager.process_once()
    original = copy.deepcopy(next(iter(manager.jobs.values())))
    name = original["roles"][0]["name"]
    container = root / "python" / (name + ".py")
    running[0] = True
    manager.configure(row, infos, force=True)
    job = next(iter(manager.jobs.values()))
    assert job["fingerprint"] == original["fingerprint"]
    assert job["generation"] != original["generation"]
    assert job["roles"][0]["name"] == name
    assert job["state"] == "waiting_exit"
    assert container.is_file()
    running[0] = False
    manager.process_once()
    assert not container.exists()
    assert job["state"] == "waiting_import"
    queued = root / "formulas" / (name + ".rzrk")
    assert queued.read_bytes() == Path(job["roles"][0]["package_path"]).read_bytes()
    content = json.loads(_cipher().decrypt(queued.read_bytes()).decode("utf-8", "surrogateescape"))["content"]
    assert job["generation"] in content
    assert original["generation"] not in content
    finish_import(manager, root)
    manager.process_once()
    assert job["state"] == "configured"


def test_switch_back_to_lite_replaces_previously_imported_container(deployment):
    manager, row, infos, running, root = deployment
    row["mode"] = "lite"
    manager.configure(row, infos)
    finish_import(manager, root)
    manager.process_once()
    lite_name = next(iter(manager.jobs.values()))["roles"][0]["name"]
    old_container = root / "python" / (lite_name + ".py")
    assert old_container.is_file()

    row["mode"] = "ctypes"
    manager.configure(row, infos)
    finish_import(manager, root)
    manager.process_once()
    assert old_container.is_file()

    row["mode"] = "lite"
    manager.configure(row, infos)
    job = next(iter(manager.jobs.values()))
    role = job["roles"][0]
    assert role["name"] == lite_name
    assert not old_container.exists()
    assert job["state"] == "waiting_import"
    queued = root / "formulas" / (lite_name + ".rzrk")
    assert queued.read_bytes() == Path(role["package_path"]).read_bytes()
    content = json.loads(_cipher().decrypt(queued.read_bytes()).decode("utf-8", "surrogateescape"))["content"]
    assert job["generation"] in content
    assert "Self-contained ctypes named-pipe entry" in content


def test_historical_generated_name_is_disabled_for_the_same_account(deployment):
    manager, row, infos, running, root = deployment
    document, _ = _read_document(root / "config" / "indexUserConfig.xml")
    section = document.getElementsByTagName("strategyTrade")[0]
    item = document.createElement("item")
    item.setAttribute("id", "10")
    item.setAttribute("name", "CFQ_CTYPES_DEADBEEF_NORMAL")
    item.setAttribute("account", ACCOUNT)
    item.setAttribute("accountType", "3")
    item.setAttribute("startupAutorun", "1")
    section.appendChild(item)
    root.joinpath("config", "indexUserConfig.xml").write_bytes(document.toxml(encoding="utf-8"))

    manager.configure(row, infos)
    manager.process_once()
    assert models(root)["CFQ_CTYPES_DEADBEEF_NORMAL"].getAttribute("startupAutorun") == "0"
    assert next(iter(manager.jobs.values()))["roles"][0]["name"] == "CFQ_%s_CREDIT_CTYPES" % ACCOUNT


def test_independent_identity_for_two_accounts_in_one_qmt(deployment):
    manager, row, infos, running, root = deployment
    manager.configure(row, infos)
    first = copy.deepcopy(next(iter(manager.jobs.values())))
    row.update(account_id="1000000002", account_key="bridge:CREDIT:1000000002")
    manager.configure(row, infos)
    assert len(manager.jobs) == 2
    roles = [job["roles"][0] for job in manager.jobs.values()]
    assert roles[0]["identity_path"] != roles[1]["identity_path"]
    assert json.loads(Path(first["roles"][0]["identity_path"]).read_text())["account_id"] == ACCOUNT
    assert len(list((root / "formulas").glob("*.rzrk"))) == 2


def test_no_account_binding_is_never_fabricated(deployment):
    manager, row, infos, running, root = deployment
    row.update(account_id="1000000002", account_key="bridge:CREDIT:1000000002")
    manager.configure(row, infos)
    finish_import(manager, root)
    manager.process_once()
    assert next(iter(manager.jobs.values()))["state"] == "waiting_account"
    document, _ = _read_document(root / "config" / "indexUserConfig.xml")
    with pytest.raises(ValueError, match="Key"):
        _account_binding(document, row["account_id"], "CREDIT", ACCOUNT_KEY)
    with pytest.raises(ValueError, match="Key"):
        _account_binding(document, ACCOUNT, "STOCK", ACCOUNT_KEY)


def test_first_login_can_start_and_next_start_prepares_real_binding(deployment):
    manager, row, infos, running, root = deployment
    config = root / "config" / "indexUserConfig.xml"
    config.write_text('<ICUserConfigFile><FormulaCatalog/><strategyTrade/></ICUserConfigFile>', encoding="utf-8")
    manager.configure(row, infos)
    prepared = manager.prepare_for_start(root)
    assert prepared["waiting_account"]
    assert not models(root)
    finish_import(manager, root)
    auth = root / "userdata" / "users" / "test_user" / "authAndConfig.xml"
    auth.parent.mkdir(parents=True)
    auth.write_text('<TTAuthAndConfigFile><TTAlgoConfigFile><AccountAuth key="%s" strategys="1"/>'
                    '</TTAlgoConfigFile></TTAuthAndConfigFile>' % ACCOUNT_KEY, encoding="utf-8")
    assert not manager.prepare_for_start(root)["waiting_account"]
    role = next(iter(manager.jobs.values()))["roles"][0]
    assert role["model_prepared"]
    assert models(root)[role["name"]].getAttribute("m_strAccountKey") == ACCOUNT_KEY


@pytest.mark.parametrize("account_type, kind", [("STOCK", "2"), ("HUGANGTONG", "7"), ("SHENGANGTONG", "11")])
def test_guosen_live_binding_keeps_empty_third_field_and_selects_account_type(deployment, account_type, kind):
    manager, row, infos, running, root = deployment
    row.update(account_type=account_type, account_key="bridge:%s:%s" % (account_type, ACCOUNT))
    config = root / "config" / "indexUserConfig.xml"
    config.write_text('<ICUserConfigFile><FormulaCatalog/><strategyTrade/></ICUserConfigFile>', encoding="utf-8")
    auth = root / "userdata" / "users" / "fixture" / "authAndConfig.xml"
    auth.parent.mkdir(parents=True)
    keys = ["%s____101________49____%s____" % (k, ACCOUNT) for k in ("2", "7", "11")]
    auth.write_text('<TTAuthAndConfigFile>' + ''.join('<AccountAuth key="%s"/>' % key for key in keys)
                    + '</TTAuthAndConfigFile>', encoding="utf-8")
    manager.configure(row, infos)
    assert not manager.prepare_for_start(root)["waiting_account"]
    role = next(iter(manager.jobs.values()))["roles"][0]
    model = models(root)[role["name"]]
    assert model.getAttribute("m_strAccountKey") == "%s____101________49____%s____" % (kind, ACCOUNT)
    assert model.getAttribute("accountType") == kind


@pytest.mark.parametrize("index, value", [(0, ""), (1, ""), (2, "bad"), (3, ""), (4, ""), (4, "9999999999")])
def test_guosen_live_binding_still_rejects_incomplete_or_wrong_identity(index, value):
    document = minidom.parseString('<ICUserConfigFile/>')
    fields = ["2", "101", "", "49", ACCOUNT, ""]
    fields[index] = value
    with pytest.raises(ValueError, match="Key"):
        _account_binding(document, ACCOUNT, "STOCK", "____".join(fields))


def test_first_start_has_a_credit_model_even_without_an_existing_model(deployment):
    manager, row, infos, running, root = deployment
    config = root / "config" / "indexUserConfig.xml"
    config.write_text('<ICUserConfigFile><FormulaCatalog/><strategyTrade/></ICUserConfigFile>', encoding="utf-8")
    auth = root / "userdata" / "users" / "test_user" / "authAndConfig.xml"
    auth.parent.mkdir(parents=True)
    auth.write_text('<TTAuthAndConfigFile><TTAlgoConfigFile><AccountAuth key="%s" strategys="1"/>'
                    '<AccountAuth key="%s" strategys="4"/></TTAlgoConfigFile></TTAuthAndConfigFile>'
                    % (ACCOUNT_KEY, ACCOUNT_KEY), encoding="utf-8")
    row["qmt_strategy"].update(live=True, autorun=True)
    manager.configure(row, infos)
    job = next(iter(manager.jobs.values()))
    role = job["roles"][0]
    model = models(root)[role["name"]]
    assert job["state"] == "waiting_import"
    assert role["model_prepared"] is True
    assert model.getAttribute("accountType") == "3"
    assert model.getAttribute("m_strAccountKey") == ACCOUNT_KEY
    assert model.getAttribute("startupAutorun") == model.getAttribute("runMode") == "1"
    assert (root / "formulas" / (role["name"] + ".rzrk")).is_file()
    assert not (root / "python" / (role["name"] + ".py")).exists()
    snapshot = config.read_bytes()
    backup_count = len(list((root / "cfquant_managed" / "backups").glob("*.xml")))
    manager.process_once()
    assert config.read_bytes() == snapshot
    assert len(list((root / "cfquant_managed" / "backups").glob("*.xml"))) == backup_count


def test_ambiguous_model_binding_does_not_fall_back_to_another_source(deployment):
    _, _, _, _, root = deployment
    document, _ = _read_document(root / "config" / "indexUserConfig.xml")
    items = document.getElementsByTagName("item")
    items[1].setAttribute("m_strAccountKey", ACCOUNT_KEY.replace("101", "102"))
    assert _resolve_account_binding(root, document, ACCOUNT, "CREDIT", cached=ACCOUNT_KEY) is None


def test_runtime_progress_requires_a_fresh_matching_generation(deployment):
    manager, row, infos, running, root = deployment
    row["qmt_strategy"]["autorun"] = True
    manager.configure(row, infos)
    job = next(iter(manager.jobs.values()))
    role = job["roles"][0]
    running[0] = True
    manager.process_once()
    assert job["state"] == "waiting_start"
    path = role["runtime_status_path"]
    _write_json(path, {"state": "running", "generation": "obsolete", "updated_at": time.time()})
    manager.process_once()
    assert job["state"] == "waiting_exit"
    assert role["reimport_required"] is True
    assert role["imported"] is False


def test_offline_deployment_retries_without_a_generation_transition(deployment):
    manager, row, infos, running, root = deployment
    manager.configure(row, infos)
    finish_import(manager, root)
    manager.process_once()
    job = next(iter(manager.jobs.values()))
    config = root / "config" / "indexUserConfig.xml"
    original = config.read_bytes()
    config.unlink()

    manager.process_once()
    assert job["state"] == "error"
    assert job["deploy_retry_count"] == 1
    assert not job.get("control_generation")
    assert not job.get("accepted_generations")

    config.write_bytes(original)
    job["deploy_retry_after"] = time.time() + 3600
    manager.process_once()
    assert job["state"] == "error"
    assert job["deploy_retry_count"] == 1

    job["deploy_retry_after"] = 0
    manager.process_once()
    assert job["state"] == "configured"
    assert "deploy_retry_count" not in job
    assert config.read_bytes() == original


@pytest.mark.parametrize("mode", ["ctypes", "lite", "socket"])
def test_all_managed_entry_variants_compile_without_executing(mode, deployment):
    manager, row, infos, running, root = deployment
    row["mode"] = mode
    manager.configure(row, infos)
    role = next(iter(manager.jobs.values()))["roles"][0]
    document = json.loads(_cipher().decrypt(Path(role["package_path"]).read_bytes()).decode("utf-8", "surrogateescape"))
    assert document["detail"]["arguName"] == []
    assert document["detail"]["importUsePwd"] is False
    assert document["detail"]["realName"] == role["name"] + ".py"
    assert document["formulaCatalog"][0].encode("utf-8", "surrogateescape").hex() == "ced2b5c4b2dfc2d4"
    ast.parse(document["content"], feature_version=(3, 6))
    compile(document["content"].encode("ascii"), role["name"], "exec")
    if mode == "socket":
        assert "# Mode: %r\n" % mode in document["content"]
        assert "# Entry: %r\n" % Path(role["source"]).name in document["content"]
    else:
        assert "_CqStrategyLease" not in document["content"]
        assert "control_path" not in document["content"]
    if mode == "lite":
        generated = ast.parse(document["content"], feature_version=(3, 6))
        assert not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                       and node.func.id in ("exec", "compile", "eval") for node in ast.walk(generated))
        with tokenize.open(str(SCRIPTS / "CFQUANT_LITE.py")) as stream:
            original = ast.parse(stream.read())
        actual = generated
        definitions = lambda tree: {node.name for node in tree.body
                                    if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
        assert definitions(actual) == definitions(original)
        original_classes = {node.name: ast.dump(node) for node in original.body if isinstance(node, ast.ClassDef)}
        actual_classes = {node.name: ast.dump(node) for node in actual.body if isinstance(node, ast.ClassDef)}
        assert actual_classes == original_classes
        assert len(document["content"].splitlines()) > 7000
        assert max(map(len, document["content"].splitlines())) < 2000
    descriptor = {"mode": mode, "generation": "test", "role": "SH", "control_path": "test", "lease_dir": "test"}
    variants = list((SCRIPTS / "同账号独立市场").glob("*.py")) + [SCRIPTS / "CFQUANT_TRADE_LOWLAT.py"]
    for path in variants:
        if mode != "socket" and not path.stem.startswith("CFQUANT_LITE" if mode == "lite" else "CFQUANT_CTYPE"):
            continue
        source = managed_source(path, role["identity_path"], role["identity"], descriptor)
        ast.parse(source, feature_version=(3, 6))
        compile(source.encode("ascii"), str(path), "exec")
        if mode == "lite" and path.stem.startswith("CFQUANT_LITE"):
            tree = ast.parse(source)
            assert not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                           and node.func.id in ("exec", "compile", "eval") for node in ast.walk(tree))
            actual = tree
            original = ast.parse(read_entry_source(path))
            classes = lambda nodes: {node.name: ast.dump(node) for node in nodes if isinstance(node, ast.ClassDef)}
            assert classes(actual.body) == classes(original.body)


def test_alias_paths_and_strict_setting_types(deployment):
    _, row, _, _, root = deployment
    assert account_qmt_roots(row) == account_qmt_roots(dict(row, qmt_dir=str(root)))
    assert normalize_strategy_settings({"enabled": True})["live"] is True
    assert normalize_strategy_settings({"enabled": True, "live": False})["live"] is False
    with pytest.raises(ValueError):
        normalize_strategy_settings({"live": "false"})
    with pytest.raises(ValueError):
        normalize_strategy_settings({"stock": "invalid"})


def test_process_once_detects_stale_runtime_generation_and_queues_reimport(deployment):
    manager, row, infos, running, root = deployment
    manager.configure(row, infos)
    finish_import(manager, root)
    manager.process_once()
    job = next(iter(manager.jobs.values()))
    role = job["roles"][0]
    old_generation = "old-runtime-generation"
    _write_json(role["runtime_status_path"], {
        "state": "running", "generation": old_generation, "updated_at": time.time(),
    })

    running[0] = True
    manager.process_once()
    control = json.loads(Path(job["control_path"]).read_text(encoding="utf-8"))
    assert control["generation"] == old_generation
    assert control["accepted_generations"] == [job["generation"]]
    assert role["reimport_required"] is True
    assert role["imported"] is False
    assert job["state"] == "waiting_exit"

    running[0] = False
    manager.process_once()
    assert job["state"] == "waiting_import"
    assert (root / "formulas" / (role["name"] + ".rzrk")).is_file()


@pytest.mark.parametrize("report_state", ["running", "stopped"])
@pytest.mark.parametrize("previous_mode", ["lite", "socket"])
def test_old_runtime_report_does_not_reset_prepared_replacement(deployment, report_state, previous_mode):
    manager, row, infos, running, root = deployment
    row["mode"] = "lite"
    manager.configure(row, infos)
    finish_import(manager, root)
    manager.process_once()
    first = copy.deepcopy(next(iter(manager.jobs.values())))
    _write_json(first["roles"][0]["runtime_status_path"], {
        "state": report_state, "generation": first["generation"], "updated_at": time.time() - 120,
    })
    if previous_mode != "lite":
        row["mode"] = previous_mode
        manager.configure(row, infos)
        finish_import(manager, root)
        manager.process_once()

    row["mode"] = "lite"
    manager.configure(row, infos, force=True)
    job = next(iter(manager.jobs.values()))
    role = job["roles"][0]
    queue = root / "formulas" / (role["name"] + ".rzrk")
    assert queue.is_file()
    assert role["model_prepared"] is True

    # The old heartbeat remains on disk until QMT has imported and started
    # the new strategy. Repeated polling or a Web restart must not undo it.
    manager = QmtStrategyManager(manager.path, SCRIPTS, lambda root: running[0])
    job = next(iter(manager.jobs.values()))
    role = job["roles"][0]
    running[0] = True
    manager.process_once()
    manager.process_once()
    assert role["reimport_required"] is False
    assert role["model_prepared"] is True
    assert role["queued"] is True
    assert job["state"] == "waiting_manual_start"

    finish_import(manager, root)
    container = root / "python" / (role["name"] + ".py")
    running[0] = False
    manager.process_once()
    manager.process_once()
    assert container.is_file()
    assert not queue.exists()
    assert role["imported"] is True
    assert job["state"] == "configured"

    _write_json(role["runtime_status_path"], {
        "state": "running", "generation": job["generation"], "updated_at": time.time(),
    })
    running[0] = True
    manager.process_once()
    assert job["state"] == "running"
    assert not job.get("control_generation")


@pytest.mark.parametrize("mode", ["ctypes", "lite", "socket"])
@pytest.mark.parametrize("encoding", ["utf-8", "gbk", "gb18030"])
def test_managed_package_executes_after_qmt_encoding_with_chinese_paths(tmp_path, encoding, mode):
    directory = tmp_path / "\u534e\u6cf0\u8bc1\u5238 QMT \u6a21\u62df"
    directory.mkdir()
    source_path = directory / "entry.py"
    identity_path = directory / "identity.json"
    identity = {"account_id": ACCOUNT, "account_type": "CREDIT", "bridge_id": "test_bridge"}
    _write_json(identity_path, identity)
    source_path.write_text(
        '# coding: utf-8\nimport json\n# \u4e2d\u6587\u6ce8\u91ca\nMESSAGE = "\u4fe1\u7528\u8d26\u53f7"\n'
        'RAW = r"\u4fe1\u7528\\n"\n'
        'MULTILINE = """first\n    second\nthird"""\n'
        'EMBEDDED_RUNTIME_CONFIG = {}\n'
        'def _runtime_config_paths():\n    return []\n'
        'def init(context):\n'
        '    if EMBEDDED_RUNTIME_CONFIG:\n'
        '        context["identity"] = {k: v for k, v in EMBEDDED_RUNTIME_CONFIG.items() if k != "managed_strategy"}\n'
        '    else:\n'
        '        with open(_runtime_config_paths()[0], encoding="utf-8") as stream:\n'
        '            context["identity"] = json.load(stream)\n'
        '    context["message"] = MESSAGE\n'
        'def order_callback(context, order):\n    context.append(order)\n'
        'def deal_callback(context, deal):\n    context.append(deal)\n', encoding="utf-8")
    value = descriptor(directory, "old")
    value["mode"] = mode
    value["runtime_status_path"] = str(directory / "runtime.status.json")
    grant(value)
    generated = managed_source(source_path, identity_path, identity, value)
    package = build_package("CFQ_ENCODING_TEST", generated)
    content = json.loads(_cipher().decrypt(package).decode("utf-8", "surrogateescape"))["content"]
    if mode == "lite":
        assert not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                       and node.func.id in ("exec", "compile", "eval") for node in ast.walk(ast.parse(content)))
    code = compile(content.encode(encoding), "<QMT byte source>", "exec")
    namespace = {}
    try:
        exec(code, namespace)
        context = {}
        namespace["init"](context)
        assert context == {"identity": identity, "message": "\u4fe1\u7528\u8d26\u53f7"}
        if mode == "socket":
            assert namespace["_cq_descriptor"] == value
            assert namespace["_runtime_config_paths"]() == [str(identity_path)]
        else:
            assert namespace["EMBEDDED_RUNTIME_CONFIG"]["managed_strategy"]["generation"] == value["generation"]
        assert namespace["RAW"] == '\u4fe1\u7528\\n'
        assert namespace["MULTILINE"] == 'first\n    second\nthird'
        callbacks = []
        namespace["order_callback"](callbacks, "order")
        namespace["deal_callback"](callbacks, "deal")
        assert callbacks == ["order", "deal"]
        if mode == "socket":
            _write_json(value["control_path"], {"enabled": False})
            namespace["order_callback"](callbacks, "stale")
            namespace["deal_callback"](callbacks, "stale")
            assert callbacks == ["order", "deal"]
    finally:
        if "_cq_guard" in namespace:
            namespace["_cq_guard"].close()


@pytest.mark.parametrize("stage", ["load", "init"])
def test_advanced_failure_closes_bridge_and_releases_account(tmp_path, stage):
    path = tmp_path / "entry.py"
    path.write_text(
        '# coding: utf-8\n'
        'class Bridge:\n'
        '    closed = False\n'
        '    def close(self):\n        self.closed = True\n'
        '_normal_bridge = Bridge()\n'
        + ('raise RuntimeError("load failure")\n' if stage == "load" else
           'def init(context):\n    raise RuntimeError("init failure")\n'), encoding="utf-8")
    value = descriptor(tmp_path, "new")
    value["mode"] = "socket"
    value["runtime_status_path"] = str(tmp_path / "runtime.status.json")
    grant(value)
    source = managed_source(path, tmp_path / "identity.json", {
        "account_id": ACCOUNT, "account_type": "STOCK", "bridge_id": "test",
    }, value)
    namespace = {}
    try:
        with pytest.raises(RuntimeError, match=stage + " failure"):
            exec(compile(source, str(path), "exec"), namespace)
            namespace["init"](None)
        assert namespace["_normal_bridge"].closed
        assert namespace["_cq_guard"].lease is None
        report = json.loads(Path(value["runtime_status_path"]).read_text(encoding="utf-8"))
        assert (report["state"], report["error"]) == ("error", stage + " failure")
        replacement = _CqStrategyLease(value).acquire(timeout=0.05)
        replacement.close()
    finally:
        if "_cq_guard" in namespace:
            namespace["_cq_guard"].close()


@pytest.mark.parametrize("mode", ["socket"])
def test_managed_runtime_uses_standard_io_when_qmt_replaces_open(tmp_path, mode):
    directory = tmp_path / "\u56fd\u91d1QMT\u4ea4\u6613\u7aef\u6a21\u62df"
    directory.mkdir()
    path = directory / "entry.py"
    path.write_text('# coding: utf-8\ndef init(context):\n    context.append("started")\n', encoding="utf-8")
    value = descriptor(directory, "new")
    value["mode"] = mode
    value["runtime_status_path"] = str(directory / "runtime.status.json")
    grant(value)
    source = managed_source(path, directory / "identity.json", {
        "account_id": ACCOUNT, "account_type": "STOCK", "bridge_id": "test",
    }, value)
    attempts = []

    def qmt_open(*args, **kwargs):
        attempts.append(args)
        raise PermissionError("QMT injected open cannot access this file")

    namespace = {"open": qmt_open}
    try:
        exec(compile(source, "<QMT strategy>", "exec"), namespace)
        calls = []
        namespace["init"](calls)
        assert calls == ["started"]
        lease = namespace["_cq_guard"]
        assert lease.allowed()
        assert json.loads(Path(value["runtime_status_path"]).read_text(encoding="utf-8"))["state"] == "loaded"
        with pytest.raises(RuntimeError, match="Another cfquant strategy"):
            namespace["_CqStrategyLease"](value).acquire(timeout=0.01)
        _write_json(value["control_path"], dict(value, enabled=False))
        namespace["init"](calls)
        assert calls == ["started"]
        namespace["stop"]()
        assert lease.lease is None
        assert json.loads(Path(value["runtime_status_path"]).read_text(encoding="utf-8"))["state"] == "stopped"
        assert attempts == []
    finally:
        if "_cq_guard" in namespace:
            namespace["_cq_guard"].close()


@pytest.mark.parametrize("content,error", [(None, "FileNotFoundError"), ("{bad", "JSONDecodeError"), ("[]", "ValueError")])
def test_unavailable_control_reports_path_and_read_error(tmp_path, content, error):
    value = descriptor(tmp_path, "new")
    if content is not None:
        Path(value["control_path"]).write_text(content, encoding="utf-8")
    lease = _CqStrategyLease(value)
    assert not lease.allowed()
    with pytest.raises(RuntimeError) as caught:
        lease.acquire()
    assert "control_file_unavailable" in str(caught.value)
    assert "desired.json" in str(caught.value)
    assert error in str(caught.value)
    assert lease.lease is None


def test_changing_only_live_and_autorun_updates_model_without_reimport(deployment):
    manager, row, infos, running, root = deployment
    manager.configure(row, infos)
    finish_import(manager, root)
    manager.process_once()
    old = copy.deepcopy(next(iter(manager.jobs.values())))
    row["qmt_strategy"].update(live=True, autorun=True)
    running[0] = True
    manager.configure(row, infos)
    assert next(iter(manager.jobs.values()))["state"] == "waiting_exit"
    assert next(iter(manager.jobs.values()))["generation"] == old["generation"]
    running[0] = False
    manager.process_once()
    model = models(root)[old["roles"][0]["name"]]
    assert model.getAttribute("runMode") == model.getAttribute("startupAutorun") == "1"
    assert len(models(root)) == 4
    assert not list((root / "formulas").glob("*.rzrk"))


def test_market_routes_only_import_market_entries_and_use_their_own_stock(deployment):
    manager, row, infos, running, root = deployment
    row["market_routing_enabled"] = True
    # Current center selections override stale keys retained by older forms.
    row["qmt_strategy"]["account_keys"] = {market: '3____999____201____49____%s____' % ACCOUNT for market in ('SH', 'SZ')}
    market_infos = []
    for market in ("SH", "SZ"):
        identity = json.loads(Path(infos[0]["path"]).read_text())
        identity.update(market=market, bridge_id="bridge_" + market,
                        position_account_key='3____%s____201____49____%s____' % ('101' if market == 'SH' else '102', ACCOUNT))
        path = root / "bin.x64" / (market + ".json")
        _write_json(path, identity)
        market_infos.append(dict(infos[0], path=str(path), market=market))
    manager.configure(row, infos + market_infos)
    job = next(iter(manager.jobs.values()))
    assert {role["role"] for role in job["roles"]} == {"SH", "SZ"}
    assert len(manager.jobs) == 1
    finish_import(manager, root)
    manager.process_once()
    for role in job["roles"]:
        model = models(root)[role["name"]]
        assert model.getAttribute("stock") == {"SH": "SH000300", "SZ": "SZ399001"}[role["role"]]
        assert model.getAttribute('m_strAccountKey') == role['identity']['position_account_key']
    assert {role["name"] for role in job["roles"]} == {"CFQ_%s_CREDIT_CTYPES_SH" % ACCOUNT, "CFQ_%s_CREDIT_CTYPES_SZ" % ACCOUNT}
    row["qmt_strategy"]["live"] = not row["qmt_strategy"].get("live", False)
    manager.configure(row, infos + market_infos)
    assert all(role['account_key'] == role['identity']['position_account_key'] for role in job['roles'])


def descriptor(tmp_path, generation, role="normal"):
    return {"control_path": str(tmp_path / "desired.json"), "lease_dir": str(tmp_path / "leases"),
            "generation": generation, "role": role, "mode": "lite" if generation == "new" else "ctypes"}


def grant(value):
    _write_json(value["control_path"], dict(value, enabled=True))


def test_runtime_heartbeat_requires_initialized_bridges_and_reports_stop(tmp_path):
    value = descriptor(tmp_path, "old")
    path = tmp_path / "runtime.status.json"
    value["runtime_status_path"] = str(path)
    grant(value)
    class Bridge:
        running = True
        context = None
        def close(self):
            self.running = False
    bridge = Bridge()
    lease = _CqStrategyLease(value).acquire()
    try:
        lease.bind({"_normal_bridge": bridge})
        assert json.loads(path.read_text())["state"] == "loaded"
        bridge.context = object()
        lease.last_report = 0
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if json.loads(path.read_text())["state"] == "running":
                break
            time.sleep(0.02)
        assert json.loads(path.read_text())["state"] == "running"
    finally:
        lease.close()
    assert json.loads(path.read_text())["state"] == "stopped"
    assert bridge.running is False


def test_failed_init_reports_error_and_releases_account_lease(tmp_path):
    value = descriptor(tmp_path, "old")
    path = tmp_path / "runtime.status.json"
    value["runtime_status_path"] = str(path)
    grant(value)
    def init(context):
        raise RuntimeError("fake QMT init failure")
    lease = _CqStrategyLease(value).acquire()
    namespace = {"init": init}
    lease.bind(namespace)
    with pytest.raises(RuntimeError, match="fake QMT init failure"):
        namespace["init"](None)
    assert lease.lease is None
    assert json.loads(path.read_text())["error"] == "fake QMT init failure"
    assert json.loads(path.read_text())["state"] == "error"


def test_mode_lease_closes_old_bridge_before_new_starts_and_gates_callbacks(tmp_path):
    old = descriptor(tmp_path, "old")
    grant(old)
    closed, calls = [], []
    lease = _CqStrategyLease(old).acquire()
    namespace = {"stop": lambda context: closed.append("old"), "handlebar": lambda context: calls.append("bar")}
    lease.bind(namespace)
    namespace["handlebar"](None)
    with pytest.raises(RuntimeError):
        _CqStrategyLease(old).acquire(timeout=0.05)
    new = descriptor(tmp_path, "new")
    grant(new)
    replacement = _CqStrategyLease(new).acquire(timeout=3)
    try:
        assert closed == ["old"]
        namespace["handlebar"](None)
        assert calls == ["bar"]
        with pytest.raises(RuntimeError):
            _CqStrategyLease(old).acquire(timeout=0.05)
    finally:
        replacement.close()
        lease.close()


def test_mode_lease_allows_same_generation_markets_but_blocks_failed_shutdown(tmp_path):
    first = descriptor(tmp_path, "old", "SH")
    grant(first)
    leases = [_CqStrategyLease(first).acquire(), _CqStrategyLease(descriptor(tmp_path, "old", "SZ")).acquire()]
    try:
        leases[0].bind({"stop": lambda context: (_ for _ in ()).throw(RuntimeError("fake close error"))})
        grant(descriptor(tmp_path, "new"))
        with pytest.raises(RuntimeError):
            _CqStrategyLease(descriptor(tmp_path, "new")).acquire(timeout=0.4)
    finally:
        from cfquant.qmt_strategy_runtime import _cq_unlock
        for lease in leases:
            lease.close()
            if lease.lease is not None:
                _cq_unlock(lease.lease)
                lease.lease = None


def test_blocking_init_can_be_stopped_during_mode_switch(tmp_path):
    old = descriptor(tmp_path, "old")
    grant(old)
    exited, entered = threading.Event(), threading.Event()
    def initialize(context):
        entered.set()
        exited.wait(5)
    lease = _CqStrategyLease(old).acquire()
    namespace = {"init": initialize, "stop": lambda context: exited.set()}
    lease.bind(namespace)
    worker = threading.Thread(target=namespace["init"], args=(None,))
    worker.start()
    try:
        assert entered.wait(2)
        grant(descriptor(tmp_path, "new"))
        assert exited.wait(2)
    finally:
        exited.set()
        worker.join(2)
        lease.close()


def test_new_mode_waits_for_inflight_request_even_after_bridge_close(tmp_path):
    old = descriptor(tmp_path, "old")
    grant(old)
    entered, finish, closed = threading.Event(), threading.Event(), threading.Event()
    class Bridge:
        def _dispatch(self):
            entered.set()
            finish.wait(5)
        def close(self):
            closed.set()
    bridge = Bridge()
    lease = _CqStrategyLease(old).acquire()
    lease.bind({"_trade_bridge": bridge})
    worker = threading.Thread(target=bridge._dispatch)
    worker.start()
    try:
        assert entered.wait(2)
        new = descriptor(tmp_path, "new")
        grant(new)
        assert closed.wait(2)
        with pytest.raises(RuntimeError):
            _CqStrategyLease(new).acquire(timeout=0.1)
        finish.set()
        worker.join(2)
        replacement = _CqStrategyLease(new).acquire(timeout=1)
        replacement.close()
    finally:
        finish.set()
        worker.join(2)
        lease.close()
