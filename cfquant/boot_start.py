"""Manage the local CFQuant Windows boot task without storing credentials."""

import ctypes
import os
from pathlib import Path
import subprocess
import sys
import threading


TASK_NAME = 'CFQuant Boot'
TASK_SOURCE = 'CFQuant/boot/v1'
TASK_LOGON_S4U = 2
TASK_TRIGGER_BOOT = 8
TASK_RUNLEVEL_HIGHEST = 1
TASK_CREATE = 2
TASK_UPDATE = 4
_lock = threading.Lock()


def _definition(service, account, root, arguments):
    task = service.NewTask(0)
    task.RegistrationInfo.Source = TASK_SOURCE
    task.RegistrationInfo.Description = 'CFQuant 开机自启动（本机控制台）'
    task.Principal.UserId = account
    task.Principal.LogonType = TASK_LOGON_S4U
    task.Principal.RunLevel = TASK_RUNLEVEL_HIGHEST
    task.Triggers.Create(TASK_TRIGGER_BOOT).Enabled = True
    task.Settings.Enabled = True
    task.Settings.StartWhenAvailable = True
    task.Settings.DisallowStartIfOnBatteries = False
    task.Settings.StopIfGoingOnBatteries = False
    task.Settings.ExecutionTimeLimit = 'PT0S'
    task.Settings.MultipleInstances = 2
    action = task.Actions.Create(0)
    action.Path = sys.executable
    action.WorkingDirectory = str(root)
    action.Arguments = arguments
    return task


def _error_code(error):
    return ((error.excepinfo and error.excepinfo[-1]) or error.hresult) & 0xffffffff


def _get_task(folder, root):
    import pythoncom
    try:
        task = folder.GetTask(TASK_NAME)
    except pythoncom.com_error as error:
        if _error_code(error) == 0x80070002:
            return None
        raise
    definition = task.Definition
    if (definition.RegistrationInfo.Source != TASK_SOURCE or definition.Actions.Count != 1
            or definition.Actions.Item(1).Type != 0
            or Path(definition.Actions.Item(1).WorkingDirectory) != root):
        raise RuntimeError('存在同名任务或其他安装目录的任务，请在 Windows 任务计划程序中核对。')
    return task


def _enabled(task, arguments):
    if task is None or not task.Enabled:
        return False
    definition = task.Definition
    action = definition.Actions.Item(1)
    return (definition.Triggers.Count == 1 and definition.Triggers.Item(1).Type == TASK_TRIGGER_BOOT
            and definition.Triggers.Item(1).Enabled and definition.Principal.LogonType == TASK_LOGON_S4U
            and definition.Principal.RunLevel == TASK_RUNLEVEL_HIGHEST
            and Path(action.Path) == Path(sys.executable) and action.Arguments == arguments)


def _manage(service, account, root, arguments, enabled):
    folder = service.GetFolder('\\')
    task = _get_task(folder, root)
    if enabled is False and task is not None:
        folder.DeleteTask(TASK_NAME, 0)
    elif enabled is True and not _enabled(task, arguments):
        definition = _definition(service, account, root, arguments)
        folder.RegisterTaskDefinition(TASK_NAME, definition, TASK_UPDATE if task else TASK_CREATE,
                                      account, '', TASK_LOGON_S4U)
    if enabled is not None:
        task = _get_task(folder, root)
    active = _enabled(task, arguments)
    if enabled is not None and (active != enabled or (not enabled and task is not None)):
        raise RuntimeError('开机任务回读与设置不一致，请检查 Windows 任务计划程序。')
    message = '已启用，下次开机时将在登录前启动。' if active else '未启用开机自启动。'
    if task is not None and not active:
        message = '任务已停用或启动配置已变化，请重新启用或移除任务。'
    return dict(enabled=active, registered=task is not None, can_manage=True, message=message)


def boot_start(root, home, runtime, enabled=None):
    root = Path(root).resolve()
    script = root / 'cfquant_web_server.py'
    reason = ''
    if sys.platform != 'win32':
        reason = '仅支持 Windows 开机自启动。'
    elif not ctypes.windll.shell32.IsUserAnAdmin():
        reason = '请以管理员身份重新启动 CFQuant 后再管理开机任务。'
    elif not script.is_file() or getattr(sys, 'frozen', False):
        reason = '当前安装缺少可用的后台启动入口。'
    if reason:
        if enabled is not None:
            raise PermissionError(reason)
        return dict(enabled=None, registered=None, can_manage=False, message=reason)
    arguments = subprocess.list2cmdline(['-E', str(script), '--home', str(home), '--runtime-dir', str(runtime)])
    try:
        import pythoncom
        import win32api
        from win32com.client import Dispatch
    except ImportError as error:
        raise RuntimeError('无法加载 Windows 任务计划组件，请检查 pywin32。') from error
    with _lock:
        initialized = False
        try:
            try:
                pythoncom.CoInitializeEx(pythoncom.COINIT_MULTITHREADED)
                initialized = True
            except pythoncom.com_error as error:
                if _error_code(error) != 0x80010106:
                    raise
            service = Dispatch('Schedule.Service')
            service.Connect()
            return _manage(service, win32api.GetUserNameEx(2), root, arguments, enabled)
        except pythoncom.com_error as error:
            raise RuntimeError('Windows 任务计划操作失败 (0x%08X)，请检查任务计划服务和批处理登录权限。'
                               % _error_code(error)) from error
        finally:
            service = None
            if initialized:
                pythoncom.CoUninitialize()
