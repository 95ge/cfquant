# A 的 TCP 接入与运维

核对日期：2026-12-10，对应 CFQuant 0.2.93。本文维护连接配置、升级顺序、队列与故障语义；组件职责和完整数据流见[运行架构](architecture.md)。

A 直接承接 SDK 请求、行情分发和账户事件。升级时同时更新 A、QMT 桥接和 Python SDK，使连接协议与配置保持一致。

经 A 的 TCP 中心路由调用 `xtdata.get_market_data_ex` 时，同一桥接的历史请求排队执行。首批最多 4 只，后续依据上一批的耗时、响应字节数与可用内存调整，目标为每批约 400 毫秒、1 MiB，最多翻倍且不超过 64 只。这是调度目标，不是延迟保证。SDK 仍一次收到按证券代码索引的完整结果。`get_market_data` 共用队列，但保留原生整批调用，以免改变跨标的时间对齐。

资金、持仓查询与下单撤单使用独立队列。A 在发下一批前为同桥接的交易让行，不中断已进入 QMT 的调用。排队和各批共用原请求超时，超时不返回部分数据。中心状态 `history_requests` 可查看队列深度、最近一批的数量、耗时及响应字节数。直连 QMT 不经过此调度。

```mermaid
flowchart LR
  Q[QMT] -->|独立行情管道| A[A 内置 TCP 分发]
  Q <-->|交易与查询管道| A
  A <-->|独立 TCP 连接| S[Python SDK]
  A <-->|内部 TCP| W[A 管理的业务工作进程]
  W --> G[算法与条件任务]
  W <-->|HTTP / WebSocket| B[浏览器]
  A -->|订阅需求与续租| Q
```

A 的业务进程负责算法/条件任务、账号配置、QMT 自动登录与恢复、监控通知、更新及清理。收发进程管理其启动、退出和异常恢复；网页是可选展示入口。关闭浏览器不停止后台任务，停止 A 会结束业务进程，不主动退出 QMT。

## 依赖、启动与升级

传输使用 Python 标准库 `socket`、`asyncio` 和 `threading`，不会在连接时自动执行 pip 安装。

SDK 使用 `CenterRpcClient` / `SocketRpcClient` 和 `tcp_transport.py` 直连 A；常规 `xtdata`、`xttrader` 调用方式保持一致。

```powershell
python -m pip install -r requirements.txt
python -m pip install --editable . --no-deps
cfquant center --socket-host 127.0.0.1 --socket-port 2049 --no-web
```

源码目录也可在安装依赖后执行 `python main.py --no-web`，无需批处理或启动前的 pip 检查；备用源和手动启动步骤见[安装源与 Python 启动](python_startup.md)。

`--no-web` 关闭页面展示，业务与管理 API 继续运行。旧的 `cfquant serve`、`cfquant_web_server.py` 和批处理入口继续启动 A，无需另外部署分发服务。

环境变量使用 `CFQUANT_SOCKET_HOST`、`CFQUANT_SOCKET_PORT`、`CFQUANT_SOCKET_TOKEN`，命令行使用 `--socket-host`、`--socket-port`。默认通信 token 为 `cfquant`；自定义 token 必须在 A、SDK 和 TCP 模式 QMT 中一致。它与网页 HTTP API Key 不同。

管理 SDK 使用 `RuntimeManager(socket_port=2049)`。账号绑定使用 `mode="socket"` 表示 TCP 高级模式，`mode="lite_advanced"` 表示管道高级模式。状态响应使用 `socket_host`、`socket_port` 和 `modes.socket`。

升级至 0.2.88 时，已保存的账号 JSON、SQLite 模式设置和 QMT 身份配置会迁移到新命名。发生修改的 JSON 或 SQLite 文件先保存同目录的 `.before-socket-config.bak` 备份；无法保存迁移时会报告错误。账号、登录设置及自定义通信 token 保留，旧默认 token 更新为 `cfquant`。远程管理保存的启动环境与资源记录也按新字段读取。旧名称只在存量配置迁移中识别，不作为新请求的别名。

用户脚本和系统环境变量需要自行改成上述名称：旧 `CFQUANT_LTTX_*`、`--lttx-*`、`RuntimeManager(lttx_port=...)`、`/api/lttx` 和 SDK 的 `web`、`web_lttx` 等参数已停用。旧 `mode="lttx"` 仅在读取已有配置文件时迁移，新提交的绑定应使用 `socket`。SDK 显式直达频道请用 `transport="direct_tcp"`，常规接入使用 `center`。

A 的 TCP 默认监听 `0.0.0.0`（全部 IPv4 网卡），默认端口为 `2049`。SDK 的 `host` 必须填写可访问的服务器 IP 或主机名，本机一般用 `127.0.0.1`；不要将监听通配地址 `0.0.0.0` 填给 SDK。TCP token 认证不提供链路加密，应在受信任网络或已有的加密隧道内使用。多个实例须分别配置 TCP 端点、命名管道和状态目录。

网页配置入口为 **设置 → SDK TCP 连接**，首页“访问设置”也可直达。填写监听地址和端口后点击 **保存并重启 A**；`127.0.0.1` 表示仅本机，指定网卡 IP 则只监听该地址。保存前校验本机地址和新端口是否可用。页面显示实际监听地址与本机连接地址，重启期间保持页面打开；只有 A 进程更换、业务服务就绪且实际监听与设置一致时，才提示生效。

配置保存在本实例运行目录的 `config/tcp-listener.json`（默认 `runtime/config/tcp-listener.json`），后续启动持续生效，优先于启动环境中的 TCP 监听地址和端口。没有网页保存记录时，可用 `CFQUANT_SOCKET_BIND_HOST` 和 `CFQUANT_SOCKET_PORT` 指定初始监听配置。TCP token 沿用原配置，本页不修改认证信息。

管理接口 `GET /api/tcp-listener` 返回 `configured`、`current` 和 `requires_restart`；`POST /api/tcp-listener` 接收 `{"bind_host":"0.0.0.0","port":2049}`，保存后自动安排完整 A 重启。返回的 `reload` 包含旧进程标识及 `expected_tcp_listener`，可结合 `/api/health` 的新进程标识和 `tcp_listener` 验证结果。接口沿用控制台管理员认证及管理 SDK 密钥授权，不属于受限查询或交易 Key 的接口范围。

此次操作会短暂中断 A 的 TCP 与业务连接，保留运行中的 QMT；订阅按原恢复机制重建，断线期间回报仍需查询核对。修改端口后，外部 SDK 和 TCP 模式 QMT 也需同步使用新端口。Web HTTP 监听配置独立，网页“Web 访问”的重载不会替代 A 的重启。保存失败不会触发重启；重启未确认时页面保留错误信息，不能仅根据“已保存”判断已经生效。

升级顺序：

1. 在维护窗口停止旧 A 与历史通信进程，确认原 TCP 端口已释放。
2. 更新源码或安装包及依赖，重新部署所用 QMT 策略入口；极致模式须同步更新主、SH、SZ 自包含脚本。
3. 启动 A，重载 QMT 桥接并重启 SDK 策略进程。刷新网页不会替换旧运行时。
4. 核对只读查询、账户回调及行情订阅，验证零消费者时停止外送、算法任务取得订阅后恢复外送、最后退订后停止。

## 请求与分发

```python
from cfquant import configure, xtdata

configure(host='127.0.0.1', port=2049, transport='tcp')
tick = xtdata.get_full_tick(['000001.SZ'])
subscription_id = xtdata.subscribe_whole_quote(['SH', 'SZ'], callback=print)
# 在业务结束时取消订阅：
xtdata.unsubscribe_quote(subscription_id)
```

`auto`、`center`、`tcp`、`socket` 都进入 A 的 `cfquant.center.request`。`get_full_tick` 查询 QMT，不要求先订阅全推，不替换为未经验证的缓存。

交易回包、普通行情查询、大型历史查询/下载以及全推订阅使用独立 SDK 连接。QMT 命名管道增加独立的 `qmt_quote` 上行连接，大包不再排在交易回包之前。核心查询、交易、控制探测及业务任务使用独立执行队列，交易按账户保持必要顺序；原生 QMT API 仍遵守其线程约束，拆分网络不能保证所有原生调用都能并行。

`XtQuantTrader.subscribe(account)` 订阅 A 的账户事件频道。频道由桥接 ID、账号及账号类型生成，同账户多个 SDK 共用一份上游注册；一个 SDK 退订不会注销其他接收者的注册。事件只编码一次再分发，频道内保持顺序。频道标识用于路由，不代替账户访问权限。

## 全推需求、断线与积压

QMT 保留一份内部全推订阅用于本地工作唤醒。只有存在 SDK、网页或 A 中算法/条件任务等消费者时，才复制、编码并上送批次。增加接收者不会增加原生全推订阅。A 按配置的数据提供者分发 `all_gp_hq`，`CFQUANT_QUOTE_BRIDGE_ID` 可显式指定来源；接收者的证券列表仅用于本地筛选。

A 周期续租，失联后租约过期停止外送，重连后重新下发需求。每个原始批次独立、有序地转发，不用最后一包覆盖包含不同股票的批次。分发端只解析路由元数据，不重复解码行情正文。

TCP 支持跨多次收发的变长帧，正文上限为 128 MiB，元数据上限 16 KiB；Pipe 单帧上限由 64 MiB 调整为 128 MiB。Pipe 与 TCP 的消息队列默认容量为 65536 帧、256 MiB，缓冲短时间集中到达的委托、成交等回报；发送容量包含正在写入的一帧。队列仍受字节预算和积压时间预算约束，不会预先分配全部容量。Pipe 大帧需要同时更新发送端和接收端，旧接收端仍按原有上限拒绝过大的帧。

| 环境变量 | 默认值 | 生效位置 |
| --- | --- | --- |
| `CFQUANT_PIPE_SEND_MAX_FRAMES` | `65536` | QMT 普通发送、独立全推发送及 Hub 的 Pipe 发送队列 |
| `CFQUANT_PIPE_SEND_MAX_BYTES` | `268435456`（256 MiB） | 上述各 Pipe 发送队列的估算内存预算 |
| `CFQUANT_PIPE_SEND_TIMEOUT` | `15`（秒） | Pipe 最老积压消息的超时预算 |
| `CFQUANT_SOCKET_MAX_FRAMES` | `65536` | A 的各 TCP 发送队列、SDK/TCP 桥的发送与接收队列、行情消费者接收队列 |

帧数配置必须为正整数；空值、零、负数或非整数会在初始化时报错，避免误设为无限队列。环境变量由各自进程读取，修改后需重启对应 A、QMT 和 SDK 进程；已有 QMT 进程不一定继承后来设置的环境变量。TCP 默认字节预算为 256 MiB、积压年龄预算仍为 10 秒。扩大帧数可以吸收短时高峰，也会提高高峰内存占用；持续消费不足仍需排查发送耗时、CPU 和接收端处理速度。

超限会关闭受影响连接并记录错误，不提供无限积压或磁盘行情缓存。成功入队不代表所有接收者已处理。`send backlog exceeded limits` 会注明触发的是 `frames` 还是 `bytes`，并记录配置上限、新消息大小和最老消息等待时间；例如小消息积压达到帧数上限时，单独调高字节预算无效。

连接丢失不会自动重放下单或撤单。账户回调沿用 SDK 订阅恢复流程；全推消费者应观察状态、错误及批次序号，断线后重新订阅并核对业务状态。断线期间不补发行情或交易事件，已执行但回包丢失的交易须查询核对。

## 状态与运维

`GET /api/pipe-hub` 的 `status.center` 包含 TCP 连接与频道订阅数、`quote_consumers`、执行器及业务服务状态。`GET /api/tcp` 返回 A 的 TCP 状态，`transport='tcp'`。TCP 随 A 启停。QMT 发送遥测分别列出普通发送队列与 `quotes` 队列。

Pipe 与 SDK TCP 发送状态包含 `buffered_frames`、`max_frames`、`max_bytes`、`peak_buffered_frames`、`peak_buffered_bytes`、`rejected_frames` 和 `discarded_frames`。峰值和计数按发送器生命周期累计；`discarded_frames` 只计关闭时尚未开始发送的消息，正在写入的一帧是否到达需要业务核对。QMT 普通发送状态中的 `last_failure` 保留最近一次发送故障的队列快照，跨管道重连保留、重建桥接实例时清空。A 的 TCP 状态也返回实际容量和超时预算。

业务日志位于 `log/center/services.log`。配置、任务恢复及订阅意图仍持久保存。行情分发不写磁盘；Web 历史展示是独立的有界内存缓存，`CFQUANT_WEB_QUOTE_HISTORY_BYTES` 默认 64 MiB，历史淘汰不表示实时流丢包。HTTP 并发上限由 `CFQUANT_HTTP_WORKERS` 控制，默认 64；慢 HTTP 连接不占用 TCP 请求执行器。

端到端延迟仍受 QMT 原生调用、Python 编码/GIL、系统调度和网络影响。离线模拟验证不能代替券商终端在开盘负载下的持续验收。
