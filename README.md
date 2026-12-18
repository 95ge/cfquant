# cfquant

CFQuant 让外部 Python 通过熟悉的 MiniQMT / `xtquant` 接口调用大 QMT 的行情、查询、交易与回调。它负责桥接与账号路由，实际数据和交易能力由券商 QMT 提供。

[官网与下载](https://cfquant.org/downloads) · [部署指南](docs/QMT部署教程.md) · [完整文档](docs/README.md) · [常见问题 QA](https://cfquant.org/qa) · [版本日志](docs/版本日志.md)

## 能做什么

- **策略迁移**：提供 `xtdata`、`XtQuantTrader`、`StockAccount`、`xtconstant` 等兼容入口；差异以[接口适配清单](docs/xtquant原版接口适配清单.md)为准。
- **部署与管理**：控制台完成账号绑定、QMT 环境准备、托管策略部署、连接检测和更新。
- **多账号接入**：按资金账号与账户类型选择 QMT 绑定，支持独立行情订阅和交易回调。
- **扩展接口**：提供 `QmtInnerApi` 原生接口、批量交易、算法交易、条件单及 HTTP / MCP 接入，详见[文档索引](docs/README.md)。

外部 SDK 通过 TCP 连接中心 A，QMT 执行实际请求。浏览器提供管理界面，关闭页面不停止后台任务。架构见[运行架构与数据流](docs/architecture.md)。

## 安装与部署

运行服务的电脑需要 **Windows、大 QMT 和 Python 3.8–3.12**。QMT 内部执行器与运行外部策略的 Python 环境分别管理。

### 首次部署：使用项目包

1. 从[官网](https://cfquant.org/downloads)下载项目包，解压到固定目录，例如 `D:\cfquant`。
2. 运行 `start_cfquant.bat`，按提示准备环境，打开 `http://127.0.0.1:8765/`。
3. 在“账号绑定”填写资金账号、账户类型和 QMT 目录，检查登录、自动启动与策略自动运行设置。
4. 保存后等待环境准备、策略部署和登录完成；需要人工验证时按页面提示处理。
5. 点击“检测连接”，确认托管策略和所需通道在线，再查询行情、资金与持仓。

日常使用只需双击根目录的 `start_cfquant.bat`。需要重启或停止时，分别运行 `restart_cfquant.bat` 或 `stop_cfquant.bat`。请保留完整目录结构，`cfquant/launcher/` 下的辅助脚本由程序自动调用。

默认使用**单 QMT 极致模式**；双端分工使用[高级模式](docs/高级模式部署指南.md)。系统管理入口策略，无需手工复制代码或新建模型。保存绑定需要重启已运行的 QMT 时，页面会列出受影响账号。

批处理无法启动时，可在项目根目录用同一个解释器安装依赖并启动：

```powershell
python -m pip install -r requirements.txt
python main.py
```

Python 路径、Conda 和安装源问题见[安装与启动](docs/python_startup.md)；详细绑定说明见[Web 账号运行配置](docs/Web账号运行配置说明.md)。

### 已有 Python 项目：安装 SDK

在实际运行策略的环境中执行；Conda 用户先激活目标环境：

```powershell
python -m pip install --upgrade cfquant
```

仅连接已有服务时直接调用 SDK。需要在当前电脑启动 CFQuant 服务时执行 `cfquant run`，或使用 `python -m cfquant`，再完成上述账号绑定。

### 其他启动与集成方式

- **通过配置启动（不推荐）**：支持指定配置文件启动服务，日常部署仍建议使用上面的 Web 配置流程。具体操作见[配置文件启动](docs/python_startup.md#通过配置文件启动不推荐)。
- **集成到自己的项目**：单 QMT 可用 `cfquant.deploy('资金账号', r'D:\QMT', live=False)` 部署模拟账号并等待桥接就绪。首次部署请关闭目标 QMT，以 **Windows 管理员权限**运行宿主程序。进度回调、账号管理、更新与回滚见[第三方项目管理 SDK](docs/第三方项目管理SDK.md)。

## 先做只读查询

本机服务和 QMT 就绪后，将 `YOUR_ACCOUNT_ID` 替换为绑定的资金账号，普通证券使用 `STOCK`，信用账户使用 `CREDIT`：

```python
from cfquant import xtdata
from cfquant.xttrader import XtQuantTrader
from cfquant.xttype import StockAccount

print(xtdata.get_full_tick(["000001.SZ"]))

account = StockAccount("YOUR_ACCOUNT_ID", "STOCK")
trader = XtQuantTrader("", account=account)
try:
    trader.start()
    print(trader.query_stock_asset(account))
    print(trader.query_stock_positions(account))
finally:
    trader.stop()
```

### 批量读取基础资料

原有单证券接口保持不变。需要一次查询多只证券或一个市场时，使用带有
`_cfbatch` 后缀的独立接口，避免改变原有策略的返回类型：

```python
from cfquant import xtdata

codes = ["000001.SZ", "600000.SH"]
details = xtdata.get_instrument_detail_cfbatch(code_list=codes, iscomplete=True)
names = xtdata.get_stock_name_cfbatch(codes)
flags = xtdata.is_stock_cfbatch(codes)

# 也可以直接按市场查询：SH、SZ、BJ、SHSZ、ALL
all_details = xtdata.get_instrument_detail_cfbatch(market="ALL")
print(details["000001.SZ"]["InstrumentName"])
```

批量接口始终返回 `{证券代码: 原单股返回值}`，即使只查询一只证券也是字典；
原来的 `get_instrument_detail("000001.SZ")` 等单股调用仍返回原格式。当前提供
`get_instrument_detail_cfbatch`、`get_stock_name_cfbatch`、`get_stock_type_cfbatch`、
`get_open_date_cfbatch`、`get_contract_expire_date_cfbatch`、
`get_contract_multiplier_cfbatch`、`is_stock_cfbatch`、`is_fund_cfbatch` 和
`is_future_cfbatch`。市场查询会根据 QMT 当前板块成分取数，较大查询会给出提醒，
并根据本机内存动态分批，预留约 5% 物理内存；内存不足时请拆分 `code_list`。
完整参数、返回格式和兼容限制见[接口适配清单](docs/xtquant原版接口适配清单.md)。

远程接入需用 `configure(host=..., port=..., token=...)` 指向目标中心：SDK TCP 默认端口为 **2049**，控制台 HTTP 默认端口为 **8765**。账号路由优先传资金账号和账户类型；显式指定 `bridge_id` 时，必须与服务端绑定一致。完整配置见[外部 Python 接入](docs/外部Python接入.md)。

迁移 MiniQMT 策略时，将导入前缀从 `xtquant` 改为 `cfquant`，并按[迁移指南](docs/miniQMT迁移到大QMT指南.md)逐项核对参数、返回字段和回调。先确认只读查询，再验证模拟委托与撤单。

## 排障与更新

| 遇到的问题 | 检查入口 |
|---|---|
| 无法启动、依赖缺失 | `log\startup\cfquant_startup.log`、[安装与启动](docs/python_startup.md) |
| QMT 未就绪 | 绑定页的环境、登录、托管策略与通道状态；[部署指南](docs/QMT部署教程.md) |
| 行情正常，交易连接失败 | [账号路由 QA](docs/QA_行情正常交易连接失败.md) |
| 接口或返回字段不一致 | [接口适配清单](docs/xtquant原版接口适配清单.md) |

通过控制台“系统设置 → 系统更新”升级项目。按提示核对 QMT 重启范围，并同步更新外部 SDK；已运行的 Python 进程需重启才能加载新代码。备份、回退和日志说明见[运维与更新](docs/运维与更新.md)。

## 更多文档

| 需求 | 文档 |
|---|---|
| TCP 配置、部署与运行架构 | [TCP 接入与运维](docs/bridge_center.md) · [运行架构](docs/architecture.md) |
| Python 与 HTTP 接口 | [外部 Python 接入](docs/外部Python接入.md) · [API 参考](docs/API_REFERENCE.md) · [大 QMT 原生接口](docs/大QMT内置接口.md) |
| 批量和算法交易 | [批量交易](docs/cftrader批量交易.md) · [TWAP / VWAP / POV](docs/algorithm_trading.md) · [条件单与仓位计划](docs/conditional_orders.md) |
| 程序管理后台服务 | [第三方项目管理 SDK](docs/第三方项目管理SDK.md) |
| AI 接入与策略迁移 | [AI 接入指南](docs/AI_AGENT_INTEGRATION.md) · [Agent Skill](docs/ai-skill/cfquant-qmt/SKILL.md) |

其余部署、行情、券商兼容和功能说明统一收录在[完整文档索引](docs/README.md)。

## 社区与许可证

[GitHub Issues](https://github.com/95ge/cfquant/issues) · [官网社区](https://cfquant.org/forum)

联系作者：微信 `shcfquant`（请注明来意），邮箱 `litaoflyme@163.com`。

<details>
<summary>项目交流群</summary>

<img width="360" height="544" alt="eb20ede9-75f1-46b5-85cc-3cfff5951683" src="https://github.com/user-attachments/assets/685a77ce-8907-4da7-8641-fc870ae6aea1" />

</details>

本项目采用 [MIT License](LICENSE) 开源。
