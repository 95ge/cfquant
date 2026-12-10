param(
    [ValidateSet('Ensure', 'VerifyService')]
    [string]$Mode = 'Ensure',
    [string]$ScriptPath,
    [ValidateSet('background', 'foreground', 'debug')]
    [string]$LaunchMode = 'background',
    [int]$Port
)

# UTF-8 with BOM is required for Chinese messages in Windows PowerShell 5.1.
# Exit codes: 0 = already elevated/verified, 200/201 = relaunched success/failure,
# 1 = denied or unable to verify. Only the real process token grants access.
function Test-CfquantAdministrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    try {
        $principal = New-Object Security.Principal.WindowsPrincipal($identity)
        return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    } finally {
        $identity.Dispose()
    }
}

function Get-CfquantLaunchEnvironment {
    # Relay launch configuration explicitly: ShellExecute elevation may rebuild
    # the environment. Never put account credentials/API keys on the command line.
    $names = @(
        'PATH', 'CONDA_PREFIX', 'CONDA_DEFAULT_ENV', 'VIRTUAL_ENV',
        'PYTHONPATH', 'PYTHONHOME', 'PYTHONUTF8', 'PYTHONIOENCODING', 'PYTHONDONTWRITEBYTECODE',
        'CFQUANT_PYTHON_EXE', 'CFQUANT_HOME', 'CFQUANT_STATE_DIR', 'CFQUANT_RUNTIME_DIR',
        'CFQUANT_LOG_DIR', 'CFQUANT_WEB_HOST', 'CFQUANT_WEB_PORT', 'CFQUANT_START_WEB_PORT',
        'CFQUANT_START_WAIT_SECONDS', 'CFQUANT_START_REUSE_WAIT_SECONDS',
        'CFQUANT_START_NO_BROWSER', 'CFQUANT_START_NO_PAUSE',
        'CFQUANT_RESTART_NO_PAUSE', 'CFQUANT_STOP_NO_PAUSE', 'CFQUANT_ADMIN_NO_PROMPT',
        'CFQUANT_PIPE_NAME', 'CFQUANT_PIPE_HUB_STATUS_FILE', 'CFQUANT_QMT_AUTO_START'
    )
    $values = @{}
    foreach ($name in $names) {
        $value = [Environment]::GetEnvironmentVariable($name, 'Process')
        if ($null -ne $value) { $values[$name] = $value }
    }
    return $values
}

function New-CfquantElevatedCommand([string]$Path, [string]$StartupMode) {
    $payload = @{
        script = [IO.Path]::GetFullPath($Path)
        mode = $StartupMode
        environment = Get-CfquantLaunchEnvironment
    } | ConvertTo-Json -Compress -Depth 4
    # The path and environment remain JSON data, never PowerShell source. The
    # encoded command also preserves Chinese paths across Windows code pages.
    $jsonLiteral = $payload.Replace("'", "''")
    $bootstrap = @'
$ErrorActionPreference = 'Stop'
try {
    $data = ConvertFrom-Json '__PAYLOAD__'
    foreach ($entry in $data.environment.PSObject.Properties) {
        [Environment]::SetEnvironmentVariable($entry.Name, [string]$entry.Value, 'Process')
    }
    $env:CFQUANT_ADMIN_RELAUNCHED = '1'
    $env:CFQUANT_ADMIN_TARGET = [string]$data.script
    $arguments = '/d /v:off /s /c ""%CFQUANT_ADMIN_TARGET%"'
    if ($data.mode -eq 'foreground') { $arguments += ' --foreground' }
    if ($data.mode -eq 'debug') { $arguments += ' --debug' }
    $arguments += '"'
    $child = Start-Process -FilePath $env:ComSpec -ArgumentList $arguments -WorkingDirectory ([IO.Path]::GetDirectoryName($data.script)) -NoNewWindow -PassThru
    $null = $child.Handle
    $child.WaitForExit()
    exit $child.ExitCode
} catch {
    Write-Host ('[ERROR] ' + $_.Exception.Message)
    exit 1
}
'@
    $bootstrap = $bootstrap.Replace('__PAYLOAD__', $jsonLiteral)
    return [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($bootstrap))
}

function Invoke-CfquantElevation([string]$Path, [string]$StartupMode) {
    if (Test-CfquantAdministrator) { return 0 }
    Write-Host '[提示] 为完善 QMT 登录功能，CFQuant 需要以管理员权限运行。'
    if ($env:CFQUANT_ADMIN_NO_PROMPT -eq '1' -or $env:CFQUANT_ADMIN_RELAUNCHED -eq '1' -or
        -not [Environment]::UserInteractive) {
        Write-Host '[提示] 请右键启动脚本，选择“以管理员身份运行”，然后重试。'
        return 1
    }
    try {
        if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
            throw 'Launch script was not found.'
        }
        Write-Host '[提示] 正在申请管理员权限，请在 Windows 授权窗口中确认。'
        $encoded = New-CfquantElevatedCommand $Path $StartupMode
        $windowStyle = 'Normal'
        if ($env:CFQUANT_START_NO_PAUSE -eq '1' -or $env:CFQUANT_RESTART_NO_PAUSE -eq '1' -or $env:CFQUANT_STOP_NO_PAUSE -eq '1') {
            $windowStyle = 'Hidden'
        }
        $process = Start-Process -FilePath (Join-Path $PSHOME 'powershell.exe') -Verb RunAs -ArgumentList "-NoProfile -ExecutionPolicy Bypass -EncodedCommand $encoded" -WorkingDirectory ([IO.Path]::GetDirectoryName($Path)) -WindowStyle $windowStyle -PassThru -ErrorAction Stop
        # Start-Process -Wait waits for descendants too, including the long-lived
        # service. Wait only for the wrapper that reports the batch exit code.
        $null = $process.Handle
        $process.WaitForExit()
        if ($process.ExitCode -eq 0) { return 200 }
        Write-Host '[提示] 管理员权限下的操作未完成，请查看启动日志。'
        return 201
    } catch {
        Write-Host '[提示] 未获得管理员权限或无法完成提权，本次操作已取消。'
        Write-Host '[提示] 为完善 QMT 登录功能，请右键脚本，选择“以管理员身份运行”。'
        return 1
    }
}

function Test-CfquantProcessElevation([int]$ProcessId) {
    if (-not ('CFQuant.ProcessToken' -as [type])) {
        Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
namespace CFQuant {
    public static class ProcessToken {
        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
        [DllImport("advapi32.dll", SetLastError = true)]
        private static extern bool OpenProcessToken(IntPtr process, uint access, out IntPtr token);
        [DllImport("advapi32.dll", SetLastError = true)]
        private static extern bool GetTokenInformation(IntPtr token, int kind, out int value, int size, out int length);
        [DllImport("kernel32.dll")]
        private static extern bool CloseHandle(IntPtr handle);
        public static bool IsElevated(int pid) {
            IntPtr process = OpenProcess(0x1000, false, pid);
            if (process == IntPtr.Zero) throw new Win32Exception();
            IntPtr token = IntPtr.Zero;
            try {
                if (!OpenProcessToken(process, 0x0008, out token)) throw new Win32Exception();
                int value, length;
                if (!GetTokenInformation(token, 20, out value, sizeof(int), out length)) throw new Win32Exception();
                return value != 0;
            } finally {
                if (token != IntPtr.Zero) CloseHandle(token);
                CloseHandle(process);
            }
        }
    }
}
'@ -ErrorAction Stop
    }
    return [CFQuant.ProcessToken]::IsElevated($ProcessId)
}

function Test-CfquantServiceElevation([int]$ServicePort) {
    try {
        $owners = @(Get-NetTCPConnection -LocalPort $ServicePort -State Listen -ErrorAction Stop |
            Select-Object -ExpandProperty OwningProcess -Unique)
        if ($owners.Count -eq 0) { throw 'No service listener.' }
        foreach ($owner in $owners) {
            if (-not (Test-CfquantProcessElevation ([int]$owner))) {
                Write-Host '[提示] 已运行的 CFQuant 服务未使用管理员权限，不能直接复用。'
                Write-Host '[提示] 为完善 QMT 登录功能，请以管理员身份运行 restart_cfquant.bat。'
                return 1
            }
        }
        return 0
    } catch {
        Write-Host '[提示] 无法确认已有服务的管理员权限，本次启动已停止。'
        Write-Host '[提示] 为完善 QMT 登录功能，请以管理员身份运行 restart_cfquant.bat。'
        return 1
    }
}

if ($MyInvocation.InvocationName -ne '.') {
    $ErrorActionPreference = 'Stop'
    try {
        if ($Mode -eq 'VerifyService') { exit (Test-CfquantServiceElevation $Port) }
        exit (Invoke-CfquantElevation $ScriptPath $LaunchMode)
    } catch {
        Write-Host '[提示] 无法检查管理员权限；为完善 QMT 登录功能，请以管理员身份运行脚本。'
        exit 1
    }
}
