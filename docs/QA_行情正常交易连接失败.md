## 问题表现

使用外部 Python 连接远端 CFQuant 时，`xtdata.get_full_tick()` 可以返回行情，但 `trader.start()` 报错：

```text
cfquant.client.CfquantError: no enabled account matches request [cfquant 0.2.92]
```

本案例在 CFQuant 0.2.92 中复现，账户为 `CREDIT` 信用账户。报错发生在启动时自动订阅账号的路由检查阶段，资产和持仓查询尚未执行。其他账户类型遇到同样报错，也可以按下文核对请求身份。

## 已确认的原因

客户端没有显式填写 `bridge_id`，SDK 却从本地旧部署配置中自动补入了一个通道 ID。远端同一资金账号、同一账户类型绑定的是另一个 ID，两者无法匹配。

以下是匿名化后的对比示例：

| 核对项 | 客户端请求 | 远端实际绑定 |
| --- | --- | --- |
| 资金账号 | `YOUR_ACCOUNT_ID` | `YOUR_ACCOUNT_ID` |
| 账户类型 | `3`，即 `CREDIT` | `CREDIT` |
| 内部通道 `bridge_id` | `acct_old_example` | `default` |
| 启用状态 | 不由客户端决定 | 已启用 |

中心会同时匹配账号、账户类型和请求中携带的通道。即使账号及类型正确，通道不同也会被拒绝。

行情查询默认使用服务端配置的行情提供者，不携带这组交易账号身份。因此，行情成功与账号订阅失败可以同时出现。

## 先确认实际请求

在**原先报错的用户电脑、同一个 Python 虚拟环境、同一个脚本**中运行诊断。不要用服务端本机的成功结果代替用户端验证。

保留原有 `configure(...)` 连接设置，在创建 `account` 后、调用 `trader.start()` 前加入：

```python
import sys
import cfquant
from cfquant.client import get_client
from cfquant.xttrader import _account_payload  # 内部方法，仅用于排查

print("Python：", sys.executable)
print("SDK 路径：", cfquant.__file__)
print("实际账号参数：", _account_payload(account))

registry = get_client().request("cfquant.registry")
print("中心：", registry.get("center"))
for key, row in registry.get("accounts", {}).items():
    if str(row.get("account_id")) == account.account_id:
        print("服务端绑定：", key, row)
```

重点对比实际账号参数与服务端绑定的 `account_id`、`account_type`、`bridge_id` 和 `enabled`。`account_type=3` 表示信用账户，是正常值，不应据此改成普通账户 `STOCK`。

界面上的通道名称可能与实际 ID 不同，应查看账号绑定中的真实 `bridge_id`，或以上述中心接口的回包为依据。分享诊断结果前请隐藏真实资金账号、主机地址和个人路径。

## 已验证的解决方法

在 `StockAccount` 上显式填写**目标中心为该账号配置的真实通道 ID**：

```python
from cfquant.xttrader import XtQuantTrader
from cfquant.xttype import StockAccount

# 沿用已经核对正确的 configure(...) 连接设置。
# 替换为自己的资金账号及服务端实际通道。
account = StockAccount(
    "YOUR_ACCOUNT_ID",
    "CREDIT",
    bridge_id="default",
)

trader = XtQuantTrader("", account=account)
try:
    trader.start()
    print(trader.query_stock_asset(account))
    print(trader.query_stock_positions(account))
finally:
    trader.stop()
```

**`default` 只是本案例的真实服务端通道，不是所有部署的通用值。** 如果你的服务端绑定是其他 ID，应填写那个 ID。

要在 `StockAccount` 对象上指定通道；仅修改全局 `configure(bridge_id=...)`，不足以覆盖旧版 SDK 从账号本地映射补入的通道。

## 这是缓存问题吗

更准确地说，这是**本地旧配置影响了远程账号路由**。SDK 有内存缓存，但映射来源是客户端磁盘上的部署配置，例如安装目录或工作目录下的 `runtime/config/cfquant_web_config.json`。

清空内存缓存或重启后，SDK 仍可能重新读入旧文件。以前部署、复制项目目录、切换服务器或调整绑定，都可能留下不同的映射，不能仅凭这个错误断定用户部署操作有误。

从 **CFQuant 0.2.93** 起，SDK 增加了隔离机制：通过中心连接时，未显式指定通道的账号交给目标中心解析，跳过客户端本地映射及其缓存。显式指定的通道仍严格保留；多个绑定同时匹配时，要求明确指定，避免选错账号。

在原先报错的 Python 环境中更新到 **0.2.93 或更新版本**，并重启使用 SDK 的策略进程，即可使用新的自动路由机制。仍使用旧版 SDK 时，可按上文显式指定服务端真实通道。仅更新服务器上的 CFQuant 不会替换另一台电脑或其他虚拟环境中的 SDK。

## 如何确认已解决

本案例修改后已确认：客户端发送的通道与服务端绑定一致，`trader.start()` 成功，随后资产查询返回 `XtAsset`，持仓查询返回 `XtPosition` 列表。

完成验证后可以删除临时诊断打印，保留业务代码中的正确通道配置。如果账号、类型、通道都一致却仍失败，请同时记录实际交易连接的地址、中心进程信息和新的完整异常堆栈，再提交反馈。
