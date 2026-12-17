# 安装源与 Python 启动

## 源码目录直接启动

使用 Python 3.8 或更高版本。在解压后的项目根目录执行，安装和启动须使用同一个解释器：

```powershell
python -m pip install -r requirements.txt --index-url https://pypi.tuna.tsinghua.edu.cn/simple
python main.py
```

依赖已经安装时直接运行第二条命令。`main.py` 不执行 pip、不调用批处理或 PowerShell，优先加载相邻源码；它启动完整中心 A、业务工作进程及 Web，继续使用已有配置和账户绑定。默认访问 `http://127.0.0.1:8765/`，也可使用已保存的端口。进程在前台运行，终端需保持打开；按 `Ctrl+C` 停止服务。

```powershell
python main.py --help
python main.py --port 8766
python main.py --no-web
python main.py --no-auto-start-qmt
python main.py --dry-run
```

`--no-web` 仅关闭页面，管理 API 和后台服务仍运行。`--no-auto-start-qmt` 禁止本次实例自动启动和定时重启 QMT。`--dry-run` 只检查启动参数。需要独立配置目录时使用 `--home D:\cfquant_state`。

`start_cfquant.bat` 保留解释器选择、自动安装、后台启动、打开浏览器与日志入口。批处理不可用时可直接使用上述命令。直接 Python 启动只跳过启动前的依赖安装；后续用户主动发起的 SDK 安装、项目升级和 QMT 运行库准备仍按对应功能执行。

批处理首次启动或升级时可能需要下载安装依赖，窗口会显示当前安装步骤、安装源及已用时间；随后持续显示等待网页就绪的进度。版本一致时跳过项目安装，仍检查必要组件。排查耗时或失败可查看 `log/startup/cfquant_startup.log`，详见[运维与更新](运维与更新.md)。

## 仅通过 pip 安装

```powershell
python -m pip install --upgrade cfquant --index-url https://pypi.org/simple
python -m cfquant
```

这条路径无需源码目录中的 `main.py`，也不依赖 `cfquant` 控制台命令是否加入 PATH。`python -m cfquant --help` 可查看同一套启动参数。

## 通过配置文件启动（不推荐）

支持使用 `--config` 指定已有的 Web 配置 JSON 文件启动服务，但不推荐作为日常部署方式；优先通过 [Web 账号运行配置](Web账号运行配置说明.md)完成初始化和绑定，让系统校验目录、准备环境并部署 QMT 策略。

需要复用已完成部署的配置时，保留对应的运行目录和数据库，在 **Windows 管理员终端**中执行。以下示例假设运行目录为 `D:\cfquant_state`，配置文件已经存在：

```powershell
python main.py --home D:\cfquant_state --config D:\cfquant_state\runtime\config\cfquant_web_config.json
```

通过 pip 安装时，将 `python main.py` 换成 `python -m cfquant`，其余参数相同。`--config` 也可通过环境变量 `CFQUANT_WEB_CONFIG_FILE` 指定；`--home` 用于选择对应的运行目录。修改配置前停止服务并备份，配置文件使用 UTF-8 编码。

指定 JSON 文件只负责加载配置，不等于已完成 QMT 环境准备、策略部署和连接验证。首次绑定或更换 QMT 目录时，仍应通过 Web 或[管理 SDK](第三方项目管理SDK.md)完成部署；管理程序自动化接入的步骤见该子文档。

## 自动安装的备用源

启动安装助手优先检查项目根目录的 `wheelhouse`。仅将从可信来源下载并核对过的依赖放入此目录。未找到 wheel 或缺包时，默认按以下顺序独立尝试：

1. 清华：`https://pypi.tuna.tsinghua.edu.cn/simple`
2. 阿里云：`https://mirrors.aliyun.com/pypi/simple`
3. CFQuant 官网：`https://cfquant.org/wheels/simple/`（Windows x64 项目依赖，不是通用 PyPI 镜像）
4. PyPI：`https://pypi.org/simple`

连接、证书、源端 HTTP 错误、超时或镜像缺包时切换下一源，成功后停止。不会通过 `--extra-index-url` 同时合并这些源；本地构建错误或权限错误直接保留失败结果。连接默认超时 10 秒、源内重试 0 次；每次 pip 执行也有进程超时，全部失败时返回错误及尝试记录。

自定义有序源列表，PowerShell 示例：

```powershell
$env:CFQUANT_PIP_INDEX_URLS = "https://mirrors.aliyun.com/pypi/simple;https://pypi.org/simple"
.\start_cfquant.bat
```

源选择优先级为 `CFQUANT_PIP_INDEX_URLS`、`CFQUANT_PIP_INDEX_URL`、`PIP_INDEX_URL`、默认列表。显式设置单源时只访问该源；企业源需要备用源时请显式配置完整列表。空的 `CFQUANT_PIP_INDEX_URL` 表示交给 pip 自己的配置处理。助手不会改写用户全局 pip 配置。

## 离线安装源码运行依赖

使用标准 Windows x64 CPython 3.8 至 3.14 时，可从 [官网离线依赖下载页](https://cfquant.org/wheels/) 选择与 `python -V` 对应的版本。使用 `Get-FileHash .\cfquant-windows-x64-cp312.zip -Algorithm SHA256`（以 3.12 为例）核对页面提供的 SHA256 清单后解压。推荐在独立虚拟环境中，进入解压目录执行：

```powershell
python -m pip install --no-index --find-links=wheelhouse --require-hashes -r requirements-lock.txt
```

然后进入源码目录执行 `python main.py`。官网包不含项目源码或 QMT 运行库。旧版本启动助手如需只用官网源，可以在项目目录的 PowerShell 中执行：

```powershell
$env:CFQUANT_PIP_INDEX_URLS = "https://cfquant.org/wheels/simple/"
.\start_cfquant.bat
```

### 自行准备依赖

在与目标机操作系统、CPU 架构及 Python 主次版本一致的联网机器上，使用同一版项目的 `requirements.txt` 下载依赖：

```powershell
python -m pip download --only-binary=:all: --dest wheelhouse -r requirements.txt --index-url https://pypi.tuna.tsinghua.edu.cn/simple
```

下载成功后，将整个 `wheelhouse` 目录放到离线机器的项目根目录，执行：

```powershell
python -m pip install --no-index --find-links=wheelhouse -r requirements.txt
python main.py
```

这只准备源码启动所需的 Python 依赖，不包含 QMT 运行库，也不执行批处理的项目安装和升级。

## 手动 pip 安装遇到故障

`requirements.txt` 不包含固定源，普通 pip 命令本身不会执行本项目的源切换逻辑。可以直接指定一个可用源重试：

```powershell
python -m pip install -r requirements.txt --index-url https://mirrors.aliyun.com/pypi/simple --timeout 10 --retries 0
python main.py
```

Conda 用户先激活目标环境，或直接使用该环境 `python.exe` 的完整路径。依赖缺失时按错误提示安装到同一解释器；依赖齐全后，启动本地服务不需要为安装检查访问 PyPI。
