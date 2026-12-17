# 官网 QMT 下载与管理

已于 2026 年 12 月 7 日部署到官网：[QMT 下载](https://cfquant.org/qmt-downloads)。

## 用户入口

官网顶部的 **QMT 下载** 打开 `/qmt-downloads`，与 CFQuant 自身的“下载”页面分开。

- 左侧按券商显示目录，可搜索名称、简称和管理员填写的别名。
- 右侧按发布日期展示版本卡片，可搜索终端名称、QMT 版本及 Python 版本，支持分页。
- 卡片显示 QMT 版本、Python 版本、运行平台、版本说明、文件大小、下载次数与用户评论；已有的历史适配记录作为补充说明保留。
- 浏览、下载和阅读评论无需登录；登录官网账号后可发表评论并删除自己的评论。
- 普通用户没有安装包上传或版本修改权限。管理员可以删除不合适的评论。

券商目录收录 56 家主流及常见券商，支持名称、简称、拼音缩写和已整理的旧名称搜索。目录名称参考[交易所会员名单](https://www.sse.org.cn/www/English/about/members/index.html)及券商官网；更名信息可查阅[国联民生证券](https://www.glms.com.cn/aboutUs/company/introduction)、[国投证券](https://www.essence.com.cn/intro/brief)。国联民生证券与民生证券保留各自目录。

目录有券商名称不代表已提供安装包。这里只提供管理员实际发布的文件或链接，不自动收集券商软件，不预置未经验证的版本和兼容记录。应选择自己开户券商对应的终端。历史版本不代表券商仍允许登录，补充说明和用户评论也不代表所有接口均已验证。回退前备份现有策略与配置。

## 管理员维护

进入现有管理后台 `/95ge`，选择 **QMT 下载**。

1. 从已有目录选择券商；未收录的券商可新增名称和搜索别名，也可以从“编辑券商”选择已有记录并修改。
2. 新建 QMT 版本，只需选择所属券商并填写 **QMT 版本号**，无需填写 CFQuant 版本。终端名称、Python 版本、发布日期和版本说明均为选填；终端名称留空时自动使用“券商名称 + QMT”，页面默认平台为 Windows x64。
3. 将本地安装包拖入虚线框，或点击虚线框选择文件；也可填写 HTTP/HTTPS 下载链接。文件支持 `.exe`、`.zip`、`.7z`、`.msi`，每次一个、最大 4 GB，不支持文件夹；选择文件时优先使用上传文件。拖入后会显示文件名和大小，可移除或重新选择，点击“保存版本”才开始上传。
4. 勾选“保存成功后上架”并保存。上传过程中显示进度，文件完整保存后再上架；不勾选则保留为草稿。
5. 版本列表支持编辑、上架、下架和管理评论。下架后，公开列表、评论查询与下载链接均不可用；已有评论仍保留在后台。

替换文件时先下架该版本。上传取消、断线或失败时清理未完成文件，保留草稿供重试，不会将半个安装包开放下载。上传成功后计算 SHA-256，可在前台展开文件信息核对。

上传期间锁定文件选择，避免误拖新文件替换当前安装包；取消后仍保留所选文件，可直接点击“保存版本”重试。拖入格式不支持的文件或多个文件时显示提示，并保留之前有效的选择。

## 部署与存储

- 部署官网后端及新增前端静态文件，重启官网服务；无需重启本地 CFQuant 或 QMT。
- 官网数据库初始化会新增 `qmt_brokers`、`qmt_versions`、`qmt_comments` 三张表，不改写 CFQuant 发布记录。
- 安装包保存在 `official_site/packages/qmt/`，内部使用随机文件名，下载时恢复管理员上传的原始文件名。请将该目录与官网数据库一起备份。
- 后端采用流式上传与下载，不把整个安装包加载到内存。单次最多一个安装包上传；下载支持 HTTP Range，可供下载器续传。
- 官网已补充常见券商目录；安装包和评论仍需管理员、用户实际录入。券商清单保存在 `official_site/tools/qmt_brokers.json`，导入时保留已有券商 ID 及其关联版本，不会自动覆盖管理员维护的名称。

如果官网前面有 Nginx 或其他反向代理，需要同步允许大文件请求。可在既有站点的 `server` 块中合并以下配置，并将 `proxy_pass` 替换为官网服务实际地址：

```nginx
location ~ ^/api/admin/qmt/versions/[0-9]+/file$ {
    client_max_body_size 4g;
    client_body_timeout 120s;
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_read_timeout 1800s;
    proxy_send_timeout 1800s;
    proxy_pass http://127.0.0.1:8780;
}
```

不要将包目录作为独立静态目录公开，否则会绕过版本上下架检查。大文件上传限制也需要在 CDN 或上游网关中保持一致。

## 接口

| 接口 | 权限与用途 |
| --- | --- |
| `GET /api/qmt/brokers` | 公开券商目录与上架版本数 |
| `GET /api/qmt/versions?broker_id=&q=&page=1` | 公开上架版本，每页 12 条；包含最新两条评论摘要 |
| `GET/HEAD /api/qmt/versions/{id}/download` | 下载上架版本，支持 Range；外部链接使用跳转 |
| `GET /api/qmt/versions/{id}/comments?page=1` | 公开评论，每页 20 条 |
| `POST /api/qmt/versions/{id}/comments` | 官网用户提交 `{"content":"使用体验"}`，最多 2000 字，提交间隔 30 秒 |
| `DELETE /api/qmt/comments/{id}` | 用户删除自己的评论 |
| `GET/POST /api/admin/qmt/brokers` | 管理员查看、新增或修改券商 |
| `GET/POST /api/admin/qmt/versions` | 管理员查看、保存版本和上下架，修改时传入 `id` |
| `POST /api/admin/qmt/versions/{id}/file?name=原文件名` | 管理员上传原始二进制文件，须有 Content-Length，版本须处于下架状态 |
| `GET /api/admin/qmt/versions/{id}/comments` | 管理员查看评论，包含已下架版本 |
| `DELETE /api/admin/qmt/comments/{id}` | 管理员删除评论 |

权限沿用官网现有管理员会话及具有站点管理权限的用户；后端独立校验权限，不依赖前端隐藏按钮。
