# 外部 Python 接入

本文说明外部程序如何通过 `cfquant` 的 MiniQMT/`xtquant` 兼容 API 调用大 QMT 行情、查询和交易能力。迁移已有 MiniQMT 策略时，优先保留原有 `xtdata`、`XtQuantTrader`、`StockAccount`、常量和回调调用，只将外部导入前缀调整为 `cfquant`，再在前端完成账户绑定。保存绑定后，系统会自动启动 QMT、安装运行环境并部署极致模式桥接入口。

批量同步、批量异步下单使用 [cftrader 批量交易](cftrader批量交易.md)，复用已有 `XtQuantTrader` 连接和回调。

## 安装

推荐直接从 PyPI 安装：

```powershell
python -m pip install -U cfquant
```

A 的 TCP 分发使用 Python 标准库，无需额外分发服务。升级时同步更新 A、QMT 脚本和 SDK，详见 [TCP 接入与升级](bridge_center.md)。

源码开发或本地调试时，在项目目录执行：

```powershell
cd D:\cfquant
python -m pip install --editable .
```

安装后可直接启动本地控制台：

```powershell
cfquant run
cfquant --help
cfquant --host 127.0.0.1 --port 8765 --open-browser
```

使用 `--home D:\cfquant-data` 可固定配置、SQLite 数据库、日志和运行状态目录。pip 安装后，QMT 加载脚本位于当前 Python 环境的 `site-packages/qmt_scripts/` 目录，可用命令查看、打开或导出：

```powershell
cfquant qmt-scripts
cfquant qmt-scripts --open
cfquant qmt-scripts --output D:\QMT\cfquant
```

兼容入口仍可使用：

```powershell
cfquant-web
cfquant-pipe-hub
```

## 推荐用法

外部程序可以按接近 `xtquant` 的方式导入：

```python
from cfquant import xtdata
from cfquant.xttrader import XtQuantTrader
from cfquant.xttype import StockAccount
```

行情查询示例：

```python
from cfquant import xtdata

tick = xtdata.get_full_tick(["000001.SZ"])
print(tick)
```

账号查询示例：

```python
from cfquant.xttrader import XtQuantTrader
from cfquant.xttype import StockAccount

account = StockAccount("2220009880")
trader = XtQuantTrader("", account=account)
trader.start()

asset = trader.query_stock_asset(account)
positions = trader.query_stock_positions(account)
print(asset, positions)
```

未显式传入或传 `0` 时，`trader.session_id` 会自动生成一个正整数，外部系统可以直接读取这个属性做实例归属。

交易账号类型：

| 账号类型 | 说明 |
| --- | --- |
| `STOCK` | 普通证券账户。 |
| `CREDIT` | 信用账户，支持担保品买卖、融资买入、融券卖出、还款还券及专项业务。 |
| `FUTURE` | 期货账户，支持 MiniQMT `FUTURE_*` 下单常量。 |
| `FUTURE_OPTION` | 期货期权账户，支持期货开平仓动作和 `OPTION_FUTURE_OPTION_EXERCISE=100`。 |
| `STOCK_OPTION` | 股票/ETF 期权账户，外部使用 MiniQMT `STOCK_OPTION_*` 常量 48-57，桥接层转换为大 QMT opType 50-59。 |

下单接口保持 MiniQMT 签名：

```python
order_id = trader.order_stock(
    account,
    stock_code,
    order_type,
    order_volume,
    price_type,
    price,
    strategy_name="strategy_name",
    order_remark="client_order_id",
)
```

期货下单示例：

```python
from cfquant import xtconstant
from cfquant.xttrader import XtQuantTrader
from cfquant.xttype import StockAccount

account = StockAccount("YOUR_FUTURE_ACCOUNT_ID", "FUTURE")
trader = XtQuantTrader("", 0, account=account)
trader.start()

order_id = trader.order_stock(
    account,
    "IF2601.IF",
    xtconstant.FUTURE_OPEN_LONG,
    1,
    xtconstant.FIX_PRICE,
    4200.0,
    strategy_name="demo_future",
    order_remark="demo_future_order",
)
```

股票期权下单示例：

```python
from cfquant import xtconstant
from cfquant.xttrader import XtQuantTrader
from cfquant.xttype import StockAccount

account = StockAccount("YOUR_OPTION_ACCOUNT_ID", "STOCK_OPTION")
trader = XtQuantTrader("", 0, account=account)
trader.start()

order_id = trader.order_stock(
    account,
    "10000001.SH",
    xtconstant.STOCK_OPTION_BUY_OPEN,
    1,
    xtconstant.FIX_PRICE,
    0.100,
    strategy_name="demo_option",
    order_remark="demo_option_order",
)
```

## 历史 K 线与实时订阅

`xtdata.get_market_data_ex()` 查询 K 线和分笔行情时沿用 MiniQMT 的用法。未订阅的代码和周期只读 QMT 本地数据，查询本身不会为它们创建订阅。缺少历史时先用 `xtdata.download_history_data()` 补充。返回空表或不足指定根数时，请检查本地历史范围。启用填充时，还需核对最后一根的时间和成交量。

需要盘中更新时，先用 `xtdata.subscribe_quote()` 或 `xtdata.subscribe_quote2()` 订阅对应代码和周期。批量查询中只有已订阅的部分读取动态行情。使用结束后调用 `xtdata.unsubscribe_quote()`，待桥接释放最后一个对应订阅后，查询恢复为本地读取。始终只需本地历史时可用 `xtdata.get_local_data()`。

此行为由 QMT 端桥接实现。升级时请确认 QMT 已加载新版桥接策略。大 QMT 原生 `ContextInfo.get_market_data_ex()` 的 `subscribe` 参数保持原有语义。

## 按次查看查询和全推延迟

把一个空字典传给关键字参数 `response_meta`。SDK 会重新填写这个字典，原有返回值和回调参数保持不变。并发查询和不同订阅各用一个字典。

```python
timing = {}
positions = trader.query_stock_positions(account, response_meta=timing)
print(timing["request_id"], timing["sdk"]["total_ms"])
print(timing["center"], timing["qmt"])
print(timing["qmt"].get("native_calls"))
```

支持 `query_stock_asset`、`query_stock_positions`、`query_stock_orders`、`query_stock_trades` 及其 `_async` 版本，还支持 `query_stock_position`、`query_stock_order`、`xtdata.get_full_tick`、`xtdata.get_market_data` 和 `xtdata.get_market_data_ex`。异步查询在结果回调前填好字典，计时从工作线程开始执行查询算起。旧桥接触发 K 线兼容重查时，`first_request` 保留首次 RPC 的信息。

查询的 `*_at` 是 Unix 时间戳，单位为秒。耗时 `*_ms` 使用本机单调时钟，以毫秒计。跨机器相减前需要校时。下表各段有包含关系，直接读取 `sdk.total_ms` 即可获得调用总耗时。

| 字段 | 采集位置 |
| --- | --- |
| `sdk.started_at`、`sdk.finished_at`、`sdk.total_ms` | SDK 查询入口到结果转换完成，包含 RPC。 |
| `rpc.sent_at`、`rpc.received_at`、`rpc.total_ms` | SDK 提交发送、取得响应以及包含解码的 RPC 总耗时。 |
| `center.received_at`、`dispatch_at`、`queue_ms` | 中心 A 收到请求、开始处理以及调度排队耗时。直连管道没有中心调度阶段。 |
| `center.forward_at`、`response_received_at`、`reply_at`、`roundtrip_ms` | A 提交转发、收到 QMT 响应、准备回包，以及转发至收到响应的往返耗时。提交和准备时刻都早于实际写出完成。 |
| `qmt.received_at`、`dequeued_at`、`receive_queue_ms` | 新版管道桥接读完请求帧、桥接取出请求以及从读帧到解析请求的耗时。没有管道读帧标记时，接收时间取桥接处理入口。 |
| `qmt.dispatch_at`、`finished_at`、`encoded_at` | QMT 桥接开始执行、执行结束和结果主体编码完成。 |
| `qmt.queue_ms`、`execute_ms`、`native_ms`、`native_calls` | 解析后排队、执行总耗时、原生调用累计耗时和各次调用明细。每次原生调用有起止时间、耗时和成功标记。 |

合并查询时，`qmt.coalesced_request_id` 标识共用的执行。每个请求保留自己的接收时间，后到请求的接收时间可能晚于共用的执行开始时间。这里测到的是 QMT 进程内桥接和原生函数调用时间，券商服务器内部时序不在此范围内。

完整字段需要 SDK、中心 A 和 QMT 桥接都加载新版代码。旧版可能只返回部分字段。整段缺失时查看该段的 `available` 和 `reason`，单个字段用 `.get()` 读取。超时的 `no_response` 表示 SDK 未收到回包，无法据此判断 QMT 是否执行。

### 全推行情

```python
batch = {}

def on_quote(quotes):
    print(batch.get("qmt_callback_at_ms"), batch.get("qmt_push_at_ms"),
          batch["received_at_ms"], batch.get("internal_latency_ms"))

sub_id = xtdata.subscribe_whole_quote(["601222.SH"], on_quote, response_meta=batch)
# 使用结束后调用 xtdata.unsubscribe_quote(sub_id)
```

全推沿用行情诊断的毫秒时间戳。每批回调前更新字典，分别记录 QMT 进入回调、准备推送和 SDK 进入回调的时间。常规编码在行情主体编码后记录推送时间，兼容编码在转换后、打包前记录。`internal_latency_ms` 是准备推送到 SDK 回调的时间差。旧桥接没有时间信息时仍交付行情。需要留存某一批时，在回调中执行 `snapshot = dict(batch)`。默认仅采样一只标的计算行情时间差，完整逐标的诊断可用 `cfquant.diagnostics.subscribe_whole_quote`。

## 默认路由

默认 `CFQUANT_TRANSPORT=auto`，通常不需要手动调用 `configure()`。

默认路由规则：

- SDK 的基础行情和交易请求直接通过 A 内置 TCP 的 `cfquant.center.request` 进入独立桥接中心 A；`auto`、`center`、`tcp`、`socket` 使用相同入口。
- A 根据保存的资金账号和桥接配置路由基础查询、交易请求，不需要 Web 进程参与。
- A 未启动或暂时不可用时，请求会报错或超时，入口保持为 A，不再回退 Web 或直连 PipeHub。A 的登记仅供状态观察，不决定 SDK 的请求入口。
- `xtdata.subscribe_whole_quote` 直接订阅 A 的 TCP 频道 `all_gp_hq`，每个订阅有独立内存队列和线程，不再进入通用回调落盘队列。需要同步升级 A、QMT 脚本和 SDK。

频道协议、启动和监控见 [独立桥接中心与 TCP 频道接入](bridge_center.md)。当前源码的算法任务、条件单和通知也统一进入 A，由 A 管理的业务工作进程执行，不依赖页面运行。

这样外部代码不需要选择或感知 QMT 运行模式。

## 强制指定通道

一般不建议新用户强制指定通道。排查问题或特殊部署时可以使用。

固定使用独立 A：`configure(transport="center")`。全推订阅始终使用 A 的 TCP 公共频道，下面的强制路由选项用于其他 RPC 请求。

配置独立 A 使用的 TCP 地址：

```python
from cfquant import configure

configure(
    transport="center",
    host="127.0.0.1",
    port=2049,
    token="cfquant",
)
```

诊断时显式直连 PipeHub（需要自行核对本机管道与账号映射）：

```python
from cfquant import configure

configure(
    transport="ctypes",
    pipe_name=r"\\.\pipe\cfquant_pipe_hub",
    timeout=15,
)
```

直达 A 内已注册的 QMT 请求频道（仅用于排查或特殊部署）：

```python
from cfquant import configure

configure(
    transport="direct_tcp",
    host="127.0.0.1",
    port=2049,
    token="cfquant",
    timeout=15,
)
```

## 环境变量

```text
CFQUANT_TRANSPORT=auto
CFQUANT_SOCKET_HOST=127.0.0.1
CFQUANT_SOCKET_PORT=2049
CFQUANT_SOCKET_TOKEN=cfquant
```

远程连接请将地址、端口和认证设置为目标中心的实际值。中心路由不依赖旧 Web 发现参数；从 0.2.93 起，未显式指定 `bridge_id` 的交易账号由目标中心解析，不从本地旧配置补入通道。多个绑定匹配或需要固定通道时，按服务端实际配置显式指定。升级后重启原策略 Python 环境，详见 [行情正常，交易连接失败](QA_行情正常交易连接失败.md)。

## 断线后的账号订阅

账号订阅成功后，SDK 会在后台约每两秒重新确认订阅。用户程序保持运行时，QMT、独立中心 A 或通信服务重启后，待桥接策略恢复授权、通道可用，SDK 会自动恢复该账号的新回调；默认 A 路由和显式配置的 Pipe/TCP 直连均适用。主动 `unsubscribe(account)` 后不会再恢复该账号，`stop()` / `disconnect()` 会停止后台恢复。此机制只恢复账号订阅，不补发停机期间的回调，也不重试委托或撤单。升级 SDK 后需先重启一次用户程序加载新代码，此后无需随 QMT 重启用户程序。

## 排查要点

### 回调内查询与下单

cfquant 默认支持在 `on_stock_order`、`on_stock_trade`、`on_order_stock_async_response` 等普通 `def` 回调中同步查询资金、持仓、委托和成交，也支持再次异步下单或撤单。无需自己新建线程，也无需调用 `set_relaxed_response_order_enabled(True)`。

TCP 和命名管道客户端将收包与用户回调分开：RPC 应答直接唤醒接口调用，推送事件交给每个客户端独立的串行回调线程。回调之间保持事件接收顺序，多个客户端之间不保证全局顺序。同步查询结果可能已包含尚在回调队列中的成交，这是默认的宽松响应时序。

`set_relaxed_response_order_enabled(False)` 保留调用兼容，但会记录警告并保持启用；当前不提供严格响应时序模式。`order_stock_async()` 仍在桥接端确认请求后返回序号，返回序号不代表成交。请求超时也不代表委托未提交，应核对订单状态，避免直接重试造成重复委托。

回调中可以等待同步接口的返回，但不要阻塞等待同一客户端的下一次成交或委托回调，否则会阻塞串行回调队列。耗时计算也会延迟后续回调并造成队列积压。此功能不自动调度 `async def` 协程回调。

停止客户端会清除待执行回调并唤醒等待中的 RPC 请求；已经进入的用户回调不能被强制中止，旧连接的回调不能在该客户端重连后继续发起请求。回调异常记录完整堆栈，不再静默忽略。升级后需重启使用 SDK 的 Python 进程。离线验证见 [回调内请求测试](../cfquant/tests/test_088_回调内请求与并发处理.py)。

### 下单参数与 JSON 类型

从 DataFrame 用 `df.at[...]`、`df.iat[...]` 取出的单个数字可能是 `numpy.int64`、`numpy.float32` 等类型。cfquant 在请求进入 TCP 或 PipeHub 之前统一转换为 Python `int`、`float`、`bool`、`str`，也会递归处理字典、列表和元组中的数值。整数不会先转浮点数，避免丢失大编号精度；不修改原始参数对象。

整张 DataFrame、Series、非零维 NumPy 数组不能当作单个价格或数量，需明确选出一个标量；真正需要集合参数的接口可显式使用 `.tolist()` 或字典。`NaN`、正负无穷、`pd.NA/NaT` 及无法识别的对象会在发送前报错，并标明如 `message.params.price` 的字段位置，不自动取第一项、补零或转为字符串。此检查是传输类型校验，不代替具体接口的价格、数量及业务规则校验。

数值转换位于 cfquant 的共用协议边界，TCP、PipeHub 及自包含极致模式入口一致；升级后重启使用 SDK 的 Python 进程，Web/QMT 侧更新后也需重新保存绑定以加载新协议代码。离线回归见 [JSON 序列化测试](../cfquant/tests/test_094_JSON序列化与参数校验.py)，不执行真实下单。

### 连接与路由

- 极致模式下，A 负责启动 QMT、安装运行环境并部署自包含入口，页面提供操作入口；接口测试需要查询通道和交易通道均在线。
- 外部 SDK 通过 TCP 直连 A，无需独立消息服务。A 的业务进程重启不停止父进程的 TCP 监听器；行情、交易、算法和通知均不依赖页面或 Web 自动发现登记。
- 不建议外部程序直接探测 `8765` HTTP 端口；端口可能被用户改掉，SDK 直接使用配置的 A TCP 地址。
- 多账号时请先在 Web“绑定”页配置资金账号、QMT 核心目录和共享行情数据源；默认使用极致模式，也可配置双 QMT 高级模式。
