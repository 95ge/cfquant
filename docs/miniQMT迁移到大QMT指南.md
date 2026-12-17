# miniQMT 迁移到大 QMT 指南

适用版本：CFQuant 0.2.95。更新日期：2026-12-11。

本文面向已经使用 `miniQMT` / `xtquant` 的策略系统，说明如何用 `cfquant` 把交易、查询和行情能力迁移到大 QMT。

CFQuant 的迁移目标是**保留 MiniQMT 策略的接口和函数调用方式**：`xtdata` 行情函数、`XtQuantTrader` 交易对象、`StockAccount` 账户对象、`xtconstant` 常量、查询方法和交易回调，按兼容清单逐项转换到大 QMT。通常只需要在策略运行环境安装 `cfquant`，将外部导入前缀从 `xtquant` 调整为 `cfquant`，并在 Web 控制台绑定大 QMT 账户和桥接入口；策略的核心业务逻辑不需要重写。兼容清单中标为部分、条件或未适配的接口仍需按实际 QMT 版本验证。

## 适用场景

适合迁移的能力：

- 买入、卖出、撤单。
- 信用、期货、期货期权、股票期权委托。
- 委托、成交、持仓、资金查询。
- 行情快照、K 线、订阅和全推行情。
- 外部 Python 多进程访问同一个资金账号。
- 多账号、多 QMT、普通、信用、期货、期货期权和股票期权账户分开绑定。

不建议直接迁移到桥接链路的能力：

- 大批量历史数据回测读取。
- 高频反复读取本地文件型行情数据。
- miniQMT 客户端连接管理类接口，例如行情服务器管理、本地数据目录工具。

`cfquant` 的定位是把大 QMT 的实时交易、查询、行情和回调能力转接给外部系统，不是替代本地数据库或回测数据引擎。策略回测需要的大批量数据建议先落到本地数据库，回测直接读库，实盘交易和少量实时查询再走 `cfquant`。

## 总体架构

迁移后的请求链路：

```text
外部策略进程
  -> cfquant Python SDK
  -> A 内置 TCP / 账号路由
  -> QMT 管道或 TCP 桥接
  -> QMT 入口脚本
  -> 大 QMT 交易、查询、行情能力
```

HTTP API 和 Web 控制台由 A 的业务工作进程提供。进程和回调路径见[运行架构](architecture.md)。

和 miniQMT 的区别：

| 项目 | miniQMT 常见方式 | cfquant 大 QMT 方式 |
| --- | --- | --- |
| 运行位置 | 外部程序直接连接 miniQMT 客户端 | 大 QMT 内运行桥接脚本，外部程序请求本地 cfquant 服务 |
| 账号识别 | 常见做法是用 `session_id` 区分连接 | 用 Web 绑定生成的 `account_key`、`bridge_id` 和账号类型路由 |
| 多进程访问 | 多进程各自创建 trader/session | 多进程统一请求本机 cfquant 服务，再由 A TCP / PipeHub 路由 |
| 数据读取 | miniQMT 本地 `xtquant` 读取较快 | 通过桥接跨进程、跨 QMT 上下文，批量读取不适合做回测主链路 |
| 低延迟交易 | 依赖 miniQMT 和券商环境 | 默认极致模式，也可采用双 QMT 高级模式；实际耗时仍取决于 QMT、柜台和网络环境 |

## 运行方式

默认使用单 QMT **极致模式**，自包含入口适配 QMT 的 Python 包导入限制。需要两个独立 QMT 分担行情/回调与交易时，可使用[高级模式](高级模式部署指南.md)。绑定完成后，A 自动准备环境、启动 QMT 并部署入口。通用模式不再作为新部署选项。

## 迁移步骤

### 1. 梳理原 miniQMT 调用

先列出当前系统实际用到的接口，不要按“整个 xtquant 全量平替”推进。

建议至少整理：

| 类型 | 常见接口 |
| --- | --- |
| 下单 | `order_stock`、`order_stock_async`，普通/信用/期货/期货期权/股票期权均保持 MiniQMT 入参签名 |
| 撤单 | `cancel_order_stock`、`cancel_order_stock_async`、`cancel_order_stock_sysid` |
| 资金 | `query_stock_asset` |
| 持仓 | `query_stock_positions`、`query_stock_position` |
| 委托 | `query_stock_orders`、`query_stock_order` |
| 成交 | `query_stock_trades` |
| 行情 | `get_full_tick`、`get_market_data`、`get_market_data_ex`、`subscribe_quote`、`subscribe_whole_quote` |

完整兼容情况见：

- [xtquant 接口适配清单](xtquant原版接口适配清单.md)
- [大 QMT 内置接口](大QMT内置接口.md)

### 2. 部署并启动 cfquant

在固定目录解压或拉取项目后启动：

```powershell
cd D:\cfquant
start_cfquant.bat
```

打开 Web 控制台：

```text
http://127.0.0.1:8765/
```

首次使用会打开账号绑定表单，与后续编辑使用同一套“账号与环境”流程，默认使用极致模式。需要双 QMT 分离运行时，在绑定页选择标注“不推荐”的[高级模式](高级模式部署指南.md)。

### 3. 在 Web 绑定账号

进入 Web“绑定”页，至少填写：

- 账号名称，必填，用来在交易监控和实例列表中识别账号。建议按用途或归属命名，例如“主交易账户”“信用账户”；字段旁的问号可查看填写说明。
- 资金账号。
- 账户类型，普通账户选 `STOCK`，信用账户选 `CREDIT`，期货账户选 `FUTURE`，期货期权账户选 `FUTURE_OPTION`，股票期权账户选 `STOCK_OPTION`。
- QMT 核心目录，必填，建议填大 QMT 的 `bin.x64` 目录。
- QMT 登录账号和密码，在同一界面填写；自动检测运行环境，优先使用可用的 Python 3.12，否则使用 Python 3.6。

新绑定默认开启自动启动、交易日重启和策略自动运行，策略自动导入管理固定启用，主图品种无需填写。共享行情、独立市场及其他选项保留在“更多设置”，完整说明见 [QMT 部署教程](QMT部署教程.md)。

多 QMT 或多券商时，每个账号会生成独立的 `bridge_id`。托管入口由部署服务注入账号身份与通道配置，极致模式使用内嵌配置，不需要用户修改脚本或猜配置文件路径。外部策略不要手工猜通道名，优先让 A 按账号配置路由。

### 4. 自动部署 QMT 入口

保存绑定后，A 的业务工作进程准备 QMT Python 运行环境、生成身份并部署托管入口，按设置启动 QMT。无需手工复制入口或新建模型；登录和人工验证按绑定页提示处理。完整流程见[QMT 部署教程](QMT部署教程.md)。

如果 QMT 关闭或重启后外部请求超时，在 Web 绑定页重新保存配置或执行连接检测；系统会清理旧连接并重新启动对应入口。

### 5. 外部 Python 接入

在运行策略的 Python 环境中安装或升级 SDK：

```powershell
python -m pip install -U cfquant
```

原 miniQMT 代码一般类似：

```python
from xtquant import xtdata
from xtquant.xttrader import XtQuantTrader
from xtquant.xttype import StockAccount
```

迁移到 `cfquant` 后：

```python
from cfquant import xtdata
from cfquant.xttrader import XtQuantTrader
from cfquant.xttype import StockAccount

account = StockAccount("YOUR_ACCOUNT_ID", "STOCK")  # 换成绑定的资金账号与类型
trader = XtQuantTrader("", account=account)
try:
    trader.start()
    print(trader.query_stock_asset(account))
    print(trader.query_stock_positions(account))
finally:
    trader.stop()
```

默认 `transport=auto` 通过 TCP 连接中心 A，浏览器无需保持打开。远端部署需明确设置目标主机、TCP 端口与令牌；账号和账户类型交给目标中心解析绑定。显式 `bridge_id` 严格匹配服务端通道，不能用本机旧配置代替目标绑定。

详细外部接入规则见 [外部 Python 接入](外部Python接入.md)。

## 交易账号和常量映射

`cfquant` 对外仍使用 MiniQMT 风格的 `StockAccount` 和 `order_stock`，账号类型决定业务语义：

| 账号类型 | 适用业务 | `order_type` 处理 |
| --- | --- | --- |
| `STOCK` | 普通证券买卖 | `STOCK_BUY=23`、`STOCK_SELL=24` 原样传入大 QMT `passorder`。 |
| `CREDIT` | 信用账户担保品买卖、融资融券、还款还券、专项业务 | MiniQMT 信用常量会映射到大 QMT 信用 opType；也可通过 `credit_action` 指定业务。 |
| `FUTURE` | 期货开平仓、套利、换月等 | MiniQMT `FUTURE_*` 常量 0-22 原样传入大 QMT `passorder`。 |
| `FUTURE_OPTION` | 期货期权开平仓、行权 | 期货类 `FUTURE_*` 常量原样传入；`OPTION_FUTURE_OPTION_EXERCISE=100` 原样传入。 |
| `STOCK_OPTION` | ETF/股票期权买开卖平、卖开买平、备兑、行权、锁券/解锁 | 外部传 MiniQMT `STOCK_OPTION_*` 常量 48-57，桥接层转换为大 QMT ETF 期权 opType 50-59。 |

Web/API 下单也遵循同一套规则：普通账户可继续传 `side=buy|sell`；信用账户可传 `credit_action`；期货和期权账户可传 `order_action`，例如 `future_open_long`、`future_open_short`、`stock_option_buy_open`。`price_type` 保持 MiniQMT 数值，默认 `FIX_PRICE=11`；固定价时 `price` 必须大于 0，市价/最新价类报价可以传 0。

## 多进程访问同一个账户

miniQMT 里经常通过不同 `session_id` 管理多个进程或多个策略实例。迁移到 `cfquant` 后，不建议继续把 `session_id` 当成主路由依据。

推荐方式：

1. 在 Web 里把真实资金账号绑定好。
2. 外部多个策略进程都使用同一个资金账号创建 `StockAccount`。
3. 多个进程统一请求本地 `cfquant` 服务。
4. Web 根据 `account_key`、`bridge_id` 和账号类型选择通道。

示例：

```python
from cfquant.xttrader import XtQuantTrader
from cfquant.xttype import StockAccount

account = StockAccount("2220009880")

# 未显式传 session_id 或传 0 时，cfquant 会自动分配一个正整数。
trader = XtQuantTrader("", account=account)
trader.start()
```

如果一个外部系统里有多个策略共享同一账户，建议在上层系统保留自己的 `strategy_id` / `client_order_id`，并写入 `strategy_name` 或 `order_remark`，方便委托和成交回查后做归属映射。

## 字段映射

迁移时不要假设 `cfquant` 返回字段和 miniQMT 完全一致。建议做一层适配层，把桥接返回对象转换成你们系统内部的稳定模型。

重点检查：

| 类别 | 需要确认的字段 |
| --- | --- |
| 下单返回 | 本地 `order_id`、异步响应序号、错误信息 |
| 撤单返回 | 撤单结果、原委托编号、系统编号撤单是否可用 |
| 委托查询 | 委托编号、合同编号、证券代码、买卖方向、价格、数量、已成数量、状态、时间 |
| 成交查询 | 成交编号、委托编号、证券代码、成交价格、成交数量、成交时间 |
| 持仓查询 | 证券代码、证券名称、持仓数量、可用数量、成本价、市值、盈亏 |
| 资金查询 | 总资产、可用资金、冻结资金、持仓市值 |
| 派生品扩展字段 | `direction`、`offset_flag`、`order_type`、`price_type`、`commission`、冻结数量、在途数量、昨仓、最新价、收益率 |

建议迁移时先把 `query_stock_orders`、`query_stock_trades`、`query_stock_positions`、`query_stock_asset` 的原始返回保存一份，再对照 miniQMT 当前字段做映射。不同券商 QMT 版本的字段名和状态枚举可能存在差异。

## 数据读取和回测建议

如果策略需要大量历史 K 线、tick、财务数据或板块数据，建议拆成两条链路：

```text
回测 / 批量分析：本地数据库、文件缓存、离线数据服务
实盘交易 / 小量实时查询：cfquant -> 大 QMT
```

原因：

- miniQMT 的本地 `xtquant` 读取本地数据通常很快。
- 大 QMT 桥接需要跨 Web、A TCP / PipeHub、QMT 策略上下文和序列化层。
- 批量历史数据读取会放大桥接开销，容易出现“策略回测慢了很多”的体感。

实盘里建议 `cfquant` 负责：

- 下单、撤单。
- 资金、持仓、委托、成交查询。
- 实时行情快照和订阅。
- QMT 回调事件转发。

不建议 `cfquant` 负责：

- 每次回测都从 QMT 批量读取全市场历史数据。
- 高频轮询大表并直接用于回测。
- 替代数据仓库。

## 延迟验证方法

不要只看一次接口耗时。建议在真实交易时段分别统计：

- `order_stock` / `order_stock_async`
- `cancel_order_stock` / `cancel_order_stock_async`
- `query_stock_asset`
- `query_stock_positions`
- `query_stock_orders`
- `query_stock_trades`
- `get_full_tick`

至少看：

- `min`
- `p50`
- `p95`
- `max`
- 超时次数
- QMT 重启或断线后的恢复情况

真实环境延迟报告单独放在本地私有文档目录维护，公开文档只保留验证方法和指标口径。

如果客户有低延迟要求，应在极致模式下对下单、撤单和交易查询进行真实环境耗时测试，不以单次请求耗时作为生产承诺。

## 推荐迁移顺序

1. 只迁移查询接口，验证资金、持仓、委托、成交字段。
2. 迁移撤单和小额测试下单，验证返回编号和状态流转。
3. 接入回调事件，确认异步下单、异步撤单和成交回报。
4. 迁移实时行情快照和订阅。
5. 多进程压测同一账号，确认并发请求、超时和断线恢复。
6. 根据实测结果调整账户、网络和 QMT 环境配置。
7. 最后清理 miniQMT 依赖和字段兼容分支。

## 常见问题

### cfquant 能完全等价替代 miniQMT 吗？

不能简单理解成完全等价。交易、查询和常用行情可以按 miniQMT 习惯做平替，但 QMT 客户端连接管理、本地数据目录、批量回测数据读取等语义不适合放到大 QMT 桥接主链路。

### 多进程访问一个账户是否支持？

支持。多个外部进程可以同时请求同一个本地 `cfquant` 服务，由 A 内置 TCP / PipeHub 路由到对应账户。迁移时建议把原来的 `session_id` 只作为兼容参数或策略侧标识，真实路由以账号绑定为准。

### 下单能否做到 50ms 以下？

需要实测。最终耗时受 QMT、券商柜台、交易时段、网络和 QMT 内部调度影响。建议在客户真实环境里跑 `p50 / p95 / max`，再判断能否满足生产要求。

### 回测速度变慢怎么办？

不要把回测所需的大批量数据读取放在桥接链路上。建议提前落本地库，回测读库，`cfquant` 只负责实盘交易、实时查询和必要行情。

### 迁移时最容易踩坑的地方是什么？

- 没有在 Web 里正确绑定账号和 QMT 核心目录。
- QMT 入口脚本没有重启，导致还在使用旧 `bridge_id` 或旧配置。
- 多 QMT 都显示 `default`，说明入口脚本没有读到对应 `cfquant_bridge_config.json`。
- 把 miniQMT 的字段结构原样假设到 cfquant 返回，导致订单编号、合同编号或状态枚举映射错误。
- 把批量历史数据和回测读取也放到桥接里，导致迁移后整体速度下降。
