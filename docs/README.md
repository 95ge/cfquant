# CFQuant 文档索引

适用版本：CFQuant 0.2.93。整理日期：2026-12-10。本文是公开资料的统一入口；运行架构按当前源码核对，旧发布包的差异请结合版本日志判断。

首次接入建议按 **项目指南 → 运行架构 → QMT 部署 → SDK/API → 验证与运维** 阅读。

## 项目与架构

- [项目指南](PROJECT_GUIDE.md)：产品定位、运行组成和首次部署。
- [运行架构与数据流](architecture.md)：A 内置 TCP、两个进程、行情与交易分离、账号分发及按需全推。
- [交互架构图](../web_dashboard/cfquant-architecture.html)：本地可打开的当前运行总览。
- [TCP 接入与运维](bridge_center.md)：端口、参数、升级、队列预算和故障语义。

## 部署、环境与运行

- [安装源与 Python 启动](python_startup.md)：备用源、手动 pip 安装、`python main.py` 和 `python -m cfquant`。
- [QMT 部署教程](QMT部署教程.md)：统一部署步骤。
- [极致模式](极致模式部署指南.md)、[高级模式](高级模式部署指南.md)：单 QMT 与双 QMT 的选择和要求。
- [Web 账号运行配置](Web账号运行配置说明.md)：绑定、模式及身份。
- [SDK Python 环境](python_sdk_environment.md)、[Python 兼容性](Python兼容性.md)。
- [QMT Python 运行时](qmt_python_runtime.md)、[QMT 启动设置](qmt_launch_settings.md)。
- [券商兼容性](qmt_broker_compatibility.md)、[国信登录](qmt_guosen_login.md)、[组件登录验证](QMT组件登录验证.md)。
- [QMT 策略自动恢复](QMT策略自动恢复.md)、[交易日自动重启与登录](QMT交易日自动重启与登录.md)。
- [运维与更新](运维与更新.md)、[第三方项目管理 SDK](第三方项目管理SDK.md)。
- [官网远程管理](官网远程管理使用说明.md)。

## SDK、API 与兼容范围

- [外部 Python 接入](外部Python接入.md)、[API 参考](API_REFERENCE.md)。
- [miniQMT 迁移到大 QMT](miniQMT迁移到大QMT指南.md)。
- [xtquant 接口适配清单](xtquant原版接口适配清单.md)：已适配项与限制。
- 基础资料批量查询请使用 `*_cfbatch` 独立接口；原有单股接口和返回格式保持不变，具体方法、市场参数、返回字典格式及内存提示见[接口适配清单](xtquant原版接口适配清单.md#基础行情信息)。
- [大 QMT 内置接口](大QMT内置接口.md)：原生函数、会话与能力边界。
- [Level2 行情](Level2行情适配说明.md)、[沪港通与深港通](沪港通与深港通.md)。

## 交易与共享服务

- [批量交易与撤单](cftrader批量交易.md)。
- [算法交易与共享全推](algorithm_trading.md)。
- [条件单、仓位计算与下单计划](conditional_orders.md)。
- [交易监控](trading_monitor.md)、[自定义消息推送](notifications.md)。

## AI 接入

- [AI 接入总览](AI_AGENT_INTEGRATION.md)。
- [AI MCP 交易指南](AI_MCP_TRADING.md)。
- [AI 策略迁移指南](AI_STRATEGY_MIGRATION.md)。
- [CFQuant QMT Agent Skill](ai-skill/cfquant-qmt/SKILL.md)。

## QA、版本与维护

- [版本日志](版本日志.md)保留各历史版本的事实，不能作为当前架构说明。
- [文档维护规范](文档维护规范.md)说明公开与内部资料边界、文档同步和归档要求。
- [官网 QA](https://cfquant.org/qa)：按报错和现象查找已验证的解决方法。
- [行情正常，交易连接失败](QA_行情正常交易连接失败.md)：检查目标中心绑定与显式通道。

产品设计、未发布方案、历史性能诊断和原始测试数据不随公开文档发布。公开文档不直接链接内部归档；旧接口或协议名称只有在兼容说明、迁移说明与版本日志中保留。
