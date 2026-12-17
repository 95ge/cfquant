# cfquant 手工测试脚本

当前通信口径：CFQuant 0.2.93，SDK 默认经原生 TCP 连接中心 A。`auto`、`center`、`tcp`、`socket` 使用同一个中心入口，QMT 部署默认使用极致模式；浏览器是否打开不决定 SDK 路由。远程测试需在原策略 Python 环境配置目标中心的地址、端口与认证，使用中心实际启用的账号和类型。

离线通信验证使用 `test_079_通信配置迁移与校验.py`、`test_080_TCP通信与订阅隔离.py`、`test_081_独立中心路由与转发.py` 和 `test_083_SDK独立中心路由.py`。其中旧协议名称只用于历史配置迁移、拒绝停用参数及阻止旧模块导入的回归验证，不是接入示例。实际查询与回调测试仍需对应 QMT 在线。

## 自动化测试编号索引

原 `test_` 开头的自动化测试现统一命名为 `test_035_中文用途.py` 至 `test_155_中文用途.py`，按环境、绑定与登录、部署、通信、行情、交易、监控、更新、网页与文档排序。保留 `test_` 前缀供 pytest 自动发现；编号用于浏览和定位，不代表测试依赖或强制执行顺序。

完整文件清单、旧名对应关系和合并说明见 [自动化测试索引](../../docs/自动化测试索引.md)。原有 1—34 号脚本编号保持不变；其中的手工交易脚本需按下文配置后单独运行。

```powershell
python -X utf8 -m pytest cfquant/tests --collect-only -q
python -X utf8 -m pytest cfquant/tests -q
```

浏览器用例需要 Playwright 和 Chromium；部分运行环境用例有平台或依赖要求，详见索引。


这个目录包含部署后的手工验证脚本和独立的 pytest 自动化测试。手工示例统一采用**修改顶部“用户配置区”，然后直接运行文件**的方式，不读取命令行参数。可以直接点击 IDE 的运行按钮，无需在文件名后添加参数。

**5、7、32、33 号会按配置提交委托，运行前务必核对账号和委托参数；31 号还需要模拟账号确认。排查连接时先把 5 号的 `CONNECT_ONLY` 改为 `True`；4 号默认只读，18 号默认跳过下单。**

## 大 QMT 接口自动化回归

[`17_大QMT接口适配测试.py`](17_大QMT接口适配测试.py)使用模拟终端及真实协议编解码，不要求启动 QMT、PipeHub 或网页，不执行真实交易和板块写入，也不接收下文手工脚本的通信参数。

```powershell
python -X utf8 -m pytest "cfquant/tests/17_大QMT接口适配测试.py" -q
```

覆盖旧名称详情、可转债部分字段、除权因子日期筛选、板块管理、批量模型、期货持仓统计、三类两融查询及交易桥优先路由。通过自动化回归不代表券商终端数据和权限已验证。

## 手工脚本环境

Level2 专项：[`29_Level2行情测试.py`](29_Level2行情测试.py) 是只读手工测试，修改顶部 `STOCK_CODE/PERIODS/SECONDS/TEST_THOUSAND` 后直接运行，不添加参数。覆盖六类周期的查询和订阅，记录有效/异常回调、查询样本及退订结果，报告写入 `log/level2_test_时间.json`。无回调或查询为空标记为待确认，不判成功；不包含任何交易操作。

[`28_Level2接口适配测试.py`](28_Level2接口适配测试.py) 是对应离线回归，包含 SDK、Web 首包转发、共用桥、旧桥及三份 LITE 内嵌实现。参见 [Level2 行情适配说明](../../docs/Level2行情适配说明.md)。

脚本默认使用 `auto`，基础行情和交易请求固定通过 TCP 直连独立中心 A；A 不可用时不会回退 Web 或直连 PipeHub。旧的 `web` / `center` 配置也映射到 A。0.2.82/0.2.83 发布包需显式使用 `center`，避免旧的自动回退。

使用默认模式时要求：

- 当前 Python 能导入本项目的 `cfquant` 包。
- A 和对应 QMT 桥接已启动；页面可关闭。

多数手工脚本在顶部提供这些通信配置，时间配置均以秒为单位：

```python
TRANSPORT = "auto"
BRIDGE_ID = "default"
REQUEST_TIMEOUT = 15.0
```

排查链路时在代码中修改 `TRANSPORT` 为 `center`、`ctypes` 或 `tcp`。18 号脚本专用于高级模式，检查所选账号对应的交易桥和普通桥。

4、5、6、7、8、18、31、32、33 号统一按以下优先级选择资金账号：调用 `main(account_id="你的资金账号")` 传入的账号、顶部 `ACCOUNT_ID`、环境变量 `CFQUANT_ACCOUNT_ID`、Web 默认账号。填写账号后直接匹配该账号的绑定，不使用其他默认账号的类型或桥接。

通常只需填写资金账号，保留下面两项为空：

```python
ACCOUNT_ID = "你的资金账号"  # 留空时使用环境变量或 Web 默认账号
ACCOUNT_TYPE = ""           # 从绑定自动识别 STOCK、CREDIT、FUTURE 等实际类型
BRIDGE_ID = ""              # 从同一绑定自动识别桥接
```

账号解析只读本地绑定配置，不连接 QMT。可通过 `CFQUANT_WEB_CONFIG_FILE` 指定配置文件；未指定时查找运行目录及项目中的 `cfquant_web_config.json`。支持 `default_account_key`、旧的 `default_account_id` 及绑定键内的账号类型。若没有默认账号，仅在存在唯一启用绑定时自动选择；多个候选会提示明确目标。

跨机器且没有绑定配置时，可手动填写 `ACCOUNT_TYPE` 和 `BRIDGE_ID`。账号不存在、绑定已停用、类型无法确定或存在歧义时会报错，不会自动当作股票账号。若填写的类型或桥接与现有绑定冲突，也会提示修正。

账号类型自动识别不会替代委托参数配置。期货账号可用于查询、回调监听和 5 号的连接诊断；32、33 号期货下单须另填期货合约、手数及 `FUTURE_*` 开平仓 `ORDER_TYPE`。4、5、7、18、31 号的下单流程使用股票买卖参数，识别为期货时会在提交前拒绝，查询和监听仍使用实际账号类型。

## 1. 行情接收测试

全推行情回调测试，写法接近 xtquant：

```python
xtdata.subscribe_whole_quote(["SH", "SZ", "BJ"], callback=on_whole_quote)
```

全推列表用于本地筛选 A 的 TCP `all_gp_hq` 频道数据，不新增 QMT 全推订阅。例如可把 `MARKETS` 改为 `"SH,SZ,BJ"`，或用 `xtdata.subscribe_whole_quote(["830799.BJ"], callback=on_whole_quote)` 筛选单只证券。实际市场范围取决于 QMT 源端配置与行情权限。返回订阅号不代表当前时段一定有行情回调。

离线回归见 [`26_全推订阅测试.py`](26_全推订阅测试.py) 和 [`27_全推订阅页面测试.py`](27_全推订阅页面测试.py)，覆盖高级、通用、自包含极致模式以及网页参数提交，不执行真实交易。

需要单证券订阅时，也可以在同一个脚本里演示：

```python
xtdata.subscribe_quote("000001.SZ", period="1d", callback=on_single_quote)
xtdata.subscribe_quote2("000001.SZ", period="1d", dividend_type="none", callback=on_single_quote2)
```

运行：

```powershell
D:\ProgramData\anaconda3\python.exe .\cfquant\tests\1_行情接收测试.py
```

默认一直运行并打印每条回调，按 `Ctrl+C` 停止。停止时会自动取消订阅。

常用代码配置：

```python
MARKETS = "SH,SZ,BJ"
SAMPLE_CODES = 3
```

同时验证全推和单证券订阅时，修改配置后直接运行文件：

```python
SECONDS = 20.0
INCLUDE_SINGLE_QUOTE = True
INCLUDE_SINGLE_QUOTE2 = True
STOCK_CODE = "000001.SZ"
```

## 2. 数据获取测试

测试实时 Tick、历史/本地行情读取、合约详情、板块成分、交易日、基础资料、指数权重、换手率、ETF、财务、因子和期权相关接口。

脚本里包含这些典型调用：

```python
xtdata.get_full_tick(stock_list)
xtdata.get_market_data(field_list, [stock_code], period, start_time, end_time, count)
xtdata.get_market_data_ex(field_list, [stock_code], period, start_time, end_time, count)
xtdata.get_local_data(field_list, [stock_code], period, start_time, end_time, count)
xtdata.get_instrument_detail(stock_code, False)
xtdata.get_stock_list_in_sector(sector_name)
xtdata.get_trading_dates(market, start_time, end_time, count)
xtdata.get_stock_name(stock_code)
xtdata.get_financial_data(financial_fields, [stock_code], start_time, end_time)
```

```powershell
D:\ProgramData\anaconda3\python.exe .\cfquant\tests\2_数据获取测试.py
```

常用代码配置：

```python
STOCK_LIST = "000001.SZ,600000.SH"
STOCK_CODE = "000001.SZ"
PERIOD = "1d"
COUNT = 5
JSON_OUTPUT = False
```

验证因子或期权接口时，在顶部填写当前 QMT 环境可用的 `FACTOR_FIELDS`、`OPTION_CODE`、`OPTION_UNDERLYING` 和 `OPTION_DATE`。多个证券或字段用逗号分隔；缺少必要配置的项目会跳过。

## 3. 数据下载测试

提交历史行情下载请求，并在下载后读取本地行情做验证。

```powershell
D:\ProgramData\anaconda3\python.exe .\cfquant\tests\3_数据下载测试.py
```

脚本会先尝试 `download_history_data2`。如果当前 QMT 环境没有这个接口，会自动回退到旧版
`download_history_data`，然后继续读取本地行情验证。

需要指定区间时，修改顶部配置：

```python
STOCK_LIST = "000001.SZ"
PERIOD = "1d"
START_TIME = "20260101"
END_TIME = "20260821"
```

同时演示财务数据下载/读取：

```python
INCLUDE_FINANCIAL = True
FINANCIAL_TABLES = "ASHAREBALANCESHEET"
FINANCIAL_FIELDS = "ASHAREBALANCESHEET.fix_assets"
```

财务下载能力依赖当前 QMT 是否暴露对应 callable。部分 QMT 环境需要先在客户端“数据管理 - 财务数据下载”中下载财务数据，再运行读取验证。

## 4. 交易委托查询测试

默认只读查询资金、持仓、委托、成交，不下单、不撤单。可选下单由 `ORDER_ACCOUNT_ID`、`ORDER_SIDE`、`ORDER_STOCK_CODE`、`ORDER_VOLUME`、`ORDER_PRICE` 等配置控制；只有 `SUBMIT_ORDER = True` 且 `ORDER_CONFIRM_TEXT` 与预览输出的 `required_confirm_text` 一致才会提交，不会自动撤单。

脚本会演示这些只读调用：

```python
trader.query_stock_asset(account)
trader.query_stock_positions(account)
trader.query_stock_orders(account, cancelable_only=False)
trader.query_stock_trades(account)
trader.query_stock_position(account, stock_code)
trader.query_stock_order(account, order_id)
trader.query_account_status()
trader.query_new_purchase_limit(account)
```

如果 `runtime/config/cfquant_web_config.json` 中有默认账号，可以直接运行：

```powershell
D:\ProgramData\anaconda3\python.exe .\cfquant\tests\4_交易委托查询测试.py
```

也可以在顶部明确填写账号：

```python
ACCOUNT_ID = "你的资金账号"
SUBMIT_ORDER = False
```

信用账号只读查询：

```python
ACCOUNT_ID = "你的信用资金账号"
```

无需手填 `CREDIT`，脚本会从绑定识别并执行信用专项查询。`ORDER_ACCOUNT_ID` 指向另一个账号时，也独立识别该下单账号的类型及桥接。

指定单笔持仓、单笔委托和 async 查询示例：

```python
STOCK_CODE = "000001.SZ"
ORDER_ID = "123456"
INCLUDE_ASYNC = True
```

## 结果判断

行情和查询脚本主要输出逐行 JSON；2、5、6 号也支持中文输出，可用顶部 `JSON_OUTPUT` 切换。18 号会保存独立报告。

- `"ok": true`：该测试项调用成功。
- `"summary"`：返回数据摘要，包含类型、条数、字段和样例。
- `"example"`：该测试项对应的 Python 调用写法。
- `"skipped": true`：该示例需要额外参数或现场数据，当前已跳过。
- `"error"`：调用失败时的错误信息。
- 行情脚本中的 `heartbeat.delta_events > 0` 表示回调仍在持续进入。
- 行情脚本出现 `gap_warning` 才表示指定时间内没有收到新回调。

## 5. 连接失败诊断

排查5号脚本连接失败时，先在顶部配置只检查连接，不提交或撤销委托：

```python
CONNECT_ONLY = True
DRY_RUN = False
SHOW_TRANSPORT_LOG = True
```

然后直接运行：

```powershell
D:\ProgramData\anaconda3\python.exe .\cfquant\tests\5_真实下单测试.py
```

`DRY_RUN = True` 优先只预览配置，不连接，不能验证链路。`CONNECT_ONLY = True` 会连接、订阅账号并在结束时断开；连接失败时，即使 `SHOW_TRANSPORT_LOG = False`，也会显示 `last_connect_error`、异常类型及失败阶段。`connect()` 仍返回 `0/-1`，详细原因保存在交易对象上。

下单前在顶部核对 `ACCOUNT_ID`、`STOCK_CODE`、`SIDE`、`PRICE`、`VOLUME`、`PRICE_TYPE`、`STRATEGY_NAME` 和 `ORDER_REMARK`。`DRY_RUN` 和 `CONNECT_ONLY` 同时为 `False` 时会实际下单。需要确认保护时设置 `REQUIRE_CONFIRM = True` 并填写匹配的 `CONFIRM_TEXT`。

## 6. 交易回调监听

`6_回调测试.py` 连接账号并打印委托、成交和错误等回调，本脚本不主动下单。修改顶部 `ACCOUNT_ID`、`DURATION` 和 `HEARTBEAT_INTERVAL` 后直接运行，账号类型自动识别。

`DURATION = 0` 持续监听，`PAYLOAD_LIMIT = 0` 不截断回调内容。`DRY_RUN = True` 只预览配置，`SHOW_TRANSPORT_LOG = True` 显示通信日志。

## 7. 同步/异步下单与回调综合测试

`7_同步异步下单测试.py` 将同步下单、异步下单、交易回调、委托查询、JSON 序列化检查和自动撤单放在一个流程中。可直接修改脚本顶部“用户配置区”的账号、标的、买卖方向、价格、数量和测试模式。

修改完成后直接运行脚本，程序会立即按照代码中的配置连接交易通道并执行测试：

```powershell
D:\ProgramData\anaconda3\python.exe .\cfquant\tests\7_同步异步下单测试.py
```

默认会自动撤销测试结束时仍可撤的委托。将顶部 `AUTO_CANCEL` 改为 `False` 会保留委托；使用前需注意，市价附近的委托可能在撤单前已经成交。

## 8. 委托及成交查询

`8_成交订单和委托订单查询测试.py` 只读查询并核对每条记录的 `order_id`。修改顶部 `ACCOUNT_ID`、`ORDER_ID`、`CANCELABLE_ONLY` 和 `MAX_ROWS` 后直接运行，账号类型自动识别。

`ORDER_ID` 留空不筛选；`MAX_ROWS = 0` 不打印明细；`CANCELABLE_ONLY = True` 只查询可撤委托，不执行撤单。

## 18. 高级模式实机联调

`18_高级模式实机联调.py` 检查高级模式桥、数据查询、交易查询和回调，并将中文报告与原始事件写入指定目录。需要所选账号处于高级模式，两侧 QMT 桥均已启动；无需将它设为默认账号。模拟账号属性由操作者确认，脚本不能独立鉴别模拟或实盘。

复测优先使用不下单模式；此模式仍会建立并释放行情订阅、尝试小范围历史行情下载，但不提交或撤销委托、不修改板块：

修改顶部代码配置后直接运行文件：

```python
ACCOUNT_ID = "你的模拟账号"
SKIP_ORDER = True
CONFIRM_SIMULATION = ""
OUTPUT_DIR = ""
```

`OUTPUT_DIR` 留空时，在项目 `private_docs` 下自动创建带时间及唯一标识的中文报告目录；也可填写路径，但必须是新的空目录，已有报告不会覆盖。

只有 `SKIP_ORDER = False` 且 `CONFIRM_SIMULATION` 与实际解析的股票或信用资金账号完全一致，才会尝试一笔 `000001.SZ`、100股、11.6元限价买入，并在发送开始10秒后尝试撤单。撤单不能保证阻止此前已发生的成交。委托通过所选账号的高级交易桥发送，避免跨传输重试；该流程不代表网页下单路径已验证。同一个结果目录存在订单标记时拒绝再次下单。

结果中的 `PASS` 仅代表具体检查条件成立；历史语义、字段枚举、真正异步时序及盘中行情回调需要分别核验。`19_实机联调判定测试.py` 是纯离线判定回归测试，不连接 QMT、不下单。

## 20. 联调问题修复回归

`20_联调问题修复测试.py` 全部使用本地假桥和假账号，不连接 QMT、不下单。覆盖委托价格枚举、异步查询和回调线程、账号快照、异常隔离、停止清理、本地行情只读参数、旧模块识别和高级模式路由。

```powershell
python -X utf8 -m pytest -q .\cfquant\tests\20_联调问题修复测试.py
```

查询类 `_async` 现在立即返回请求序号，通过后台线程取得结果，在独立线程调用回调。调用方应等待事件或保持进程运行，不再假设方法返回时列表已经填充。调用 `trader.stop()` 清理工作线程；查询失败与回调异常记录在 `cfquant.xttrader` 日志中，不触发伪造的成功回调。

## 21. 单股行情订阅

`21_单股行情订阅测试.py` 分别统计单股回调、通用行情事件和原始事件，默认订阅 `000001.SZ` 的 `tick` 并观察 12 秒。修改顶部 `STOCK_CODE`、`PERIOD`、`SECONDS` 和 `USE_QUOTE2` 后直接运行。

跨机器连接可配置 `TRANSPORT`、`HOST` 和 `PORT`。`TOKEN = None` 使用运行时配置，不要把真实凭据提交到 Git。

## 30. cftrader 批量下单性能基准

`30_cftrader批量下单性能基准.py` 使用本地假 QMT 交易桥复测 100 单的批量同步、100 次单笔同步、批量异步和 100 次单笔异步耗时。不连接 Web、TCP、PipeHub 或真实 QMT，不产生真实委托；结果用于观察 SDK 到桥接分发和本地 `passorder` 循环的协议开销。

```powershell
python -X utf8 .\cfquant\tests\30_cftrader批量下单性能基准.py
```

## 31. cftrader 模拟账号批量下单测试

`31_cftrader模拟账号批量下单测试.py` 使用指定的资金账号并自动识别类型及桥接，不再固定到某个模拟信用账号。确认是模拟账号后，将 `CONFIRM_SIMULATION_ACCOUNT` 填为实际解析的资金账号；未确认时拒绝连接及下单。脚本按批量同步、100 次单笔同步、批量异步和 100 次单笔异步四条路径提交委托并统计耗时，默认测试 `600000.SH`，每笔 100 股，价格按行情参考价自动折算；运行结束会按本次备注前缀查询委托并撤掉可撤订单。

```powershell
python -X utf8 .\cfquant\tests\31_cftrader模拟账号批量下单测试.py
```

## 32、33. 异步及同步下单回调

32 号执行多笔异步下单并核对回调；33 号核对同步返回的订单号与委托回调。两个脚本均优先使用 `ACCOUNT_ID`，留空读取默认账号，自动识别信用、股票或期货类型及桥接。`CONFIG_FILE = None` 使用统一配置发现，也可指定文件路径。32 号可用 `DRY_RUN = True` 只预览；33 号直接执行下单。

## 代码配置回归

9 至 17、19、20、22、23 号、30 号以及 `test_*.py` 是自动化测试，不是连接账号的手工示例。pytest 运行方式保持不变，正式产品的 CLI 及其测试不受本次调整影响。

`22_连接诊断测试.py`、`23_示例配置测试.py` 和 `test_043_示例资金账号解析.py` 使用临时账号配置及替身客户端检查账号选择、类型与桥接识别、连接诊断和下单保护，不连接 QMT、不提交委托：

```powershell
python -m pytest -q "cfquant/tests/22_连接诊断测试.py" "cfquant/tests/23_示例配置测试.py" "cfquant/tests/test_043_示例资金账号解析.py"
```
