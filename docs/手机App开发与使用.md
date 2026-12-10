# CFQuant 手机 App：开发与使用

当前为 Android 0.1.1 测试版。App 使用官网个人账号，通过现有远程代理管理本地 CFQuant。手机不直接连接本地 TCP 2049 端口；本地仍需先启用「系统设置 → 官网远程管理」。

## 下载与更新

官网下载页左侧提供悬浮 App 入口：宽屏直接展示二维码，窄屏默认收起为贴边按钮，点击展开；原版本下载内容的位置保持不变。独立页面为 [cfquant.org/app](https://cfquant.org/app)。App 下载不要求登录；安卓浏览器扫码进入后开始下载。微信扫码会展示「右上角 → 在浏览器打开」提示，也可以使用手机浏览器扫码。iOS 显示暂未提供版本。

App 启动时检查新版，在「我的 → 软件更新」或登录页的「检查更新」中查看版本说明、下载并确认安装。首次需要允许 CFQuant 安装应用，授权返回后点击「继续安装」。打开系统安装器不代表安装成功；完成安装并重新打开后，以实际版本号为准。

0.1.0 没有更新入口，需先下载本版 APK 覆盖安装一次。保留已有测试版签名，覆盖安装可保留登录和配置。后续版本提高 `package.json` 的 `version` 与 `androidVersionCode`；同一已发布版本的 APK 不应替换内容。

增量包按旧 APK 的 SHA-256 精确匹配，使用 CFQDLT01 的复制与新增数据指令，压缩传输后在手机中合成完整签名 APK。安装前检查文件大小、SHA-256、包名、签名证书和递增版本号；缺少匹配补丁、合成或校验失败时回退完整包。完整包仍无法通过校验时停止安装。下载中断后可重试续传，不修改正在运行的安装文件。

此功能面向官网分发版本，使用安卓系统安装流程。相关平台规则见 [Android 版本管理](https://developer.android.com/studio/publish/versioning)和[应用安装权限](https://developer.android.com/reference/android/content/pm/PackageManager#canRequestPackageInstalls())。

## 当前支持

- 官网个人账号登录与退出；Android 登录会话使用系统密钥库加密，账号密码不保存。
- 部署列表、搜索、在线筛选、服务与绑定状态；前台每 5 秒刷新，后台暂停。
- 添加和编辑部署、配置官网权限、查看及轮换项目密钥、撤销接入、删除部署。
- 启动、停止、重启 CFQuant；重启指定绑定的 QMT，并确认同终端受影响账号。
- 查询持仓、委托、成交，查看任务进度、分页结果及操作记录。
- 双端权限校验、过期状态禁用控制、重复提交保护、登录过期清理与查询结果过期提示。

控制操作需要输入部署名称确认。服务启停保留 QMT；QMT 重启会暂时中断对应终端连接。任务提交成功与执行成功分别显示；网络中断导致提交未确认时，使用「核对提交结果」重试同一请求，不创建新的请求标识。Android 会加密保存待核对请求，重启 App 后仍可继续核对。

项目密钥只在当前展示窗口保留，关闭窗口或进入后台即清除。Android 禁止截图及最近任务预览捕获，以保护账户数据和密钥。查询结果只在内存展示，超过 5 分钟后不可再查看，需要重新查询。

## 本地开发

工程位于 `mobile_app/`，与 Python 核心版本独立。界面和接口逻辑可供后续 iOS 工程复用；当前仅加入 Android 平台，尚未实现 iOS Keychain 存储与签名打包。

工具链使用 Node.js 24、JDK 21、Android SDK 36、Gradle 8.14.3。Android 最低版本为 7.0（API 24），还需要可用的 Android System WebView。

```powershell
cd mobile_app
npm ci
npm run dev
```

打开 `http://127.0.0.1:5178`。浏览器开发服务器通过固定官网地址转发 `/api`；浏览器登录会话仅保存在内存，刷新后需重新登录。浏览器预览连接的是真实官网，真实控制操作会作用于对应本地部署。

Android 使用 Capacitor 原生 HTTP 接口访问固定的 `https://cfquant.org`。不关闭服务端的跨站保护，不放宽 TLS 校验，不支持明文 HTTP。业务沿用 `/api/auth/login`、`/api/me` 和 `/api/remote/v1/instances`，未增加第二套账户或任务协议。

相关平台资料：[Capacitor Android](https://capacitorjs.com/docs/v8/android)、[原生 HTTP](https://capacitorjs.com/docs/v8/apis/http)、[Android 本地插件](https://capacitorjs.com/docs/v8/android/custom-code)。

## Android 打包

默认复用以下 D 盘工具和缓存：

| 用途 | 默认位置 |
| --- | --- |
| Android SDK | `D:\android-sdk` |
| Gradle | `D:\gradle\gradle-8.14.3` |
| Gradle 依赖、调试签名 | `D:\gradle\cfquant-cache` |
| npm 下载缓存 | `D:\.npm-cache` |
| 临时构建文件 | `D:\android-build\cfquant-temp` |
| 官网测试 APK | `mobile_app\artifacts\cfquant-mobile-0.1.1-beta.apk` |

```powershell
npm run android:beta
```

脚本先检查 TypeScript、构建界面并同步 Android，再使用已有 Java 执行 Gradle。启动 JVM 与构建 JVM 参数保持一致，避免额外 Gradle daemon 的本机连接依赖。工具路径可通过 `scripts/build-android.ps1` 参数覆盖；新增工具、下载和缓存均应放在 D 盘。

官网产物为 `mobile_app/artifacts/cfquant-mobile-0.1.1-beta.apk`，关闭 Android 调试标记，沿用 0.1.0 的测试签名，供官网测试分发；`npm run android:debug` 仍可生成开发调试包。签名文件和密码不提交到 Git，更换签名会影响覆盖升级兼容性。

## 准备官网更新文件

在 `mobile_app/` 执行，所有文件仍位于 D 盘：

```powershell
python scripts/package-release.py --apk artifacts/cfquant-mobile-0.1.1-beta.apk --base artifacts/cfquant-mobile-0.1.0-debug.apk
```

`--base` 可重复提供不同旧版 APK；后续发布应包含上一官网版本作为基包。没有基包时只发布完整包。脚本检查 APK 实际版本和签名，使用 App 内同一 Java 引擎重建并逐字节验证差分；差分包不足以节省 10% 时不发布该补丁。

输出目录为 `artifacts/mobile-release/`，含按 SHA-256 命名的 APK、差分包、中文 `latest.json` 和版本归档。先把 APK 与补丁上传至官网 `PACKAGE_DIR/mobile/` 并校验散列，再原子替换 `latest.json`。保留旧散列文件，以便已经开始下载的客户端继续完成更新。更新手机 App 不修改 Python 核心的发布元数据。

公开接口：`GET /api/mobile/releases/latest`；下载地址由响应中的 `release.apk.url` 和 `release.deltas[].url` 给出，支持 HEAD、Range 和 ETag。版本清单禁止缓存；不可变安装包可长期缓存。尚未发布时 `release` 为 `null`，缺失完整包时返回 503，缺失差分包时保留完整包下载。

## 自动化验证

```powershell
npm test
npm run test:browser
npm run build
```

浏览器测试完全拦截远程 API，使用合成账号、部署和任务，不连接真实交易系统。已安装 Chromium 时可用 `CFQUANT_CHROMIUM_EXECUTABLE` 指向已有浏览器；若需安装浏览器，先设置 `PLAYWRIGHT_BROWSERS_PATH=D:\android-build\cfquant-playwright` 再运行 `npx playwright install chromium`，避免写入 C 盘。

截图位于 `mobile_app/artifacts/screenshots/`，测试报告与构建产物均被忽略。原生密钥库、系统后台行为和真实网络连接仍需在 Android 设备上验收。

0.1.1 覆盖状态、更新流程、手机交互、官网匿名下载与微信提示，以及 Java 差分重建、错误基包、截断与越界补丁。真实 APK 差分在发布准备时再次重建并逐字节核对。构建机 ADB 启动曾出现 `failed to create fdevent interrupt socketpair`，系统安装权限、安装器和覆盖更新的数据保留仍需 Android 真机验收。
