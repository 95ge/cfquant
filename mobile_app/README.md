# CFQuant Mobile

CFQuant 远程管理的 Android 客户端，当前测试版本为 0.1.1，支持官网扫码下载与 App 内 APK 增量更新。

- [开发、运行与 Android 打包](../docs/手机App开发与使用.md)
- `src/`：React / TypeScript 界面与远程管理接口。
- `android/`：Android 工程与系统密钥库会话存储。
- `tests/`：接口状态机与手机页面回归。

在此目录运行 `npm ci`、`npm run dev`，或执行 `npm run android:beta` 生成关闭调试标记、兼容已有测试版签名的官网测试包。
官网账号密码和本地项目密钥均不写入源码。浏览器预览仅在内存中保留登录会话。
