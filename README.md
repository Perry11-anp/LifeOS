# LifeOS

LifeOS 是个人生活管理工具，支持 Windows 离线使用，也支持 Android App 和电脑共用的云端部署。「今日计划」汇集当天事项、运动安排和月底盘点，「成功日记」用于每天复盘，首页「板块入口」可直达年度计划、事业、健康、财富等模块。

## 安装 Windows 版

双击 `LifeOS-Windows-x64-Setup.exe`，按提示安装，再从开始菜单打开「LifeOS」。默认浏览器会打开 `http://127.0.0.1:8765/`，可离线使用。资料保存在当前 Windows 用户的 `%LOCALAPPDATA%\LifeOS\lifeos.sqlite3`，覆盖安装和卸载都会保留资料。直接使用免安装版时，保留整个 `LifeOS` 文件夹并双击 `LifeOS.exe`。两种启动方式使用同一份本地资料。更新、备份、恢复和重置步骤见 [Windows 使用说明](USER_GUIDE.txt)。

在「数据与设置 → 应用更新」点「检查更新」。有新版时，点「下载 Windows 更新」，再从浏览器的下载列表打开安装包。首次从不带此入口的旧版升级，需要先运行一次新版安装包。下载私有发布时，浏览器需要登录有仓库访问权限的 GitHub 账号。

## Vercel 和 Supabase 云端部署

GitHub 保存源码和版本，Vercel 运行应用，Supabase 提供持久数据库和可选的邮箱密码登录。个人使用可选 Vercel Hobby 和 Supabase Free。Android App 从手机桌面启动，和电脑端使用同一个项目及数据。[Vercel Hobby](https://vercel.com/docs/plans/hobby) · [Supabase Free](https://supabase.com/pricing)

1. 在 Supabase 创建 Free 项目，按文件名顺序应用 [数据库迁移](supabase/migrations)。关闭公开注册并在 Authentication 的 Users 页面创建一个邮箱已验证的用户，记下用户 UUID。创建只供 LifeOS 使用的数据库登录角色，授予 `lifeos_private` 的 `USAGE` 和其两张表的 `SELECT`、`INSERT`、`UPDATE`、`DELETE`。云端函数通过 Supabase 的 Transaction pooler 连接这个角色。[连接 PostgreSQL](https://supabase.com/docs/guides/database/connecting-to-postgres)
2. 在个人 Vercel Hobby 空间导入 GitHub 私有仓库，生产分支选 `main`。仓库的 [Vercel 配置](vercel.json) 构建 Vue 并启动 Python API。设置下表生产环境变量后部署。
3. 在 GitHub 仓库设置 `LIFEOS_SITE_URL` 为实际生产 HTTPS 地址，并按 [Android 构建说明](mobile/android/README.md) 配置签名及 Vercel 的私有 Release 读取权限。运行 **Android APK** 工作流后，正式签名 APK 会发布到私有 GitHub Release。日常网页更新推送到 `main` 后交给 Vercel 部署，网页版和 App 打开或刷新时就是新版。Android App 可在「数据与设置 → 应用更新」下载并安装签名一致的新 APK。
4. 在 App 新增一条测试事项，刷新电脑端确认显示同一记录。在「数据与设置」下载 `.lifeos` 备份，并定期验证能打开预览。迁移旧资料时，从现有版本导出，随后在云端预览并确认恢复。

| Vercel 生产环境变量 | 取值 |
| --- | --- |
| `SUPABASE_URL` | Supabase 项目的 HTTPS URL，邮箱密码模式使用 |
| `SUPABASE_PUBLISHABLE_KEY` | 该项目的 Publishable key，邮箱密码模式使用 |
| `LIFEOS_DATABASE_URL` | 专用角色的 Supabase Transaction pooler 连接串，使用 TLS |
| `LIFEOS_OWNER_ID` | 应用所有者在 Supabase Auth 中的用户 UUID，切换授权方式时沿用原值 |
| `LIFEOS_SESSION_SECRET` | 至少 32 字节的随机密钥，保存在 Vercel，更换时各设备需要重新授权 |
| `LIFEOS_DEVICE_KEY_HASH` | 可选，设置设备授权码的 SHA-256 哈希后关闭邮箱密码登录 |
| `LIFEOS_PUBLIC_OWNER_ID` | 可选，为公开站点生成一个独立 UUID。设置后访客直接进入，并共用这个 UUID 下的资料 |
| `LIFEOS_ORIGIN` | App 实际访问的生产 HTTPS 地址，不带末尾 `/`。省略时使用 Vercel 的生产域名 |
| `LIFEOS_TIME_ZONE` | 应用日历时区，默认 `Asia/Shanghai` |

云端沿用 `.lifeos` 备份格式和 SQLite 业务逻辑，将 SQLite 快照按事务保存在 Supabase。受 Vercel 临时空间约束，云端数据库上限为 64 MiB，备份传输上限为 65 MiB。免费项目长期低活跃时可能暂停，数据和备份保留期限以平台为准。[Supabase 暂停说明](https://supabase.com/docs/guides/platform/free-project-pausing)

### 公开站点

在 Vercel 生产环境添加 `LIFEOS_PUBLIC_OWNER_ID`，可用 `[guid]::NewGuid()` 生成值，再重新部署。此值必须与原有的 `LIFEOS_OWNER_ID` 不同。所有访客都会直接进入并能读写公开资料区，首次使用时为空。公开站点的 App 没有「应用更新」，签名 APK 请通过私有 GitHub Release 获取。

### 设备授权

在只供自己使用的部署中，可运行下面的命令生成一个随机授权码（第一行）及其哈希（第二行）。妥善保存授权码，把第二行加入 Vercel 生产环境的 `LIFEOS_DEVICE_KEY_HASH` 后重新部署。

```powershell
python -c "from hashlib import sha256; from secrets import token_urlsafe; key = token_urlsafe(32); print(key); print(sha256(key.encode()).hexdigest())"
```

自定义授权码可使用 12 至 43 个英文字母、数字、短横线或下划线。可在本地运行 `python -c "from getpass import getpass; from hashlib import sha256; print(sha256(getpass().encode('ascii')).hexdigest())"` 计算哈希。

浏览器或 Android App 首次打开时，输入第一行授权码。设备会记住授权，有效授权在日常打开时自动续期。清除浏览器或 App 数据、在侧栏或更多页面取消此设备授权，或超过一年未使用后，需要重新输入授权码。更换哈希并重新部署会撤销所有设备原有的授权。云端资料仍由原来的 `LIFEOS_OWNER_ID` 读取。

## Railway 云端部署

Railway 可以直接构建仓库里的 Docker 镜像。手机和电脑通过平台提供的 HTTPS 地址登录，共用持久卷上的 SQLite 数据库。

1. 安装 Railway CLI 和 Caddy CLI。在仓库根目录运行以下命令，登录后创建服务、挂载持久卷并生成 HTTPS 地址。源码直接从本地上传，无需 Git 远端。[Railway CLI](https://docs.railway.com/cli) · [Caddy 安装](https://caddyserver.com/docs/install)

   ```powershell
   railway login
   railway init --name LifeOS
   railway add --service lifeos
   railway volume add --mount-path /data
   railway domain --port 8080
   ```

2. 运行 `caddy hash-password`，按提示输入用于登录 LifeOS 的密码。在 Railway 服务的 **Variables** 中把生成的哈希填入 `LIFEOS_PASSWORD_HASH`，并设置 `PORT=8080`。密码和哈希都应保存在仓库之外。[Caddy 密码哈希](https://caddyserver.com/docs/command-line#caddy-hash-password)

3. 在服务的 **Settings** 中将副本数保持为 1，健康检查路径设为 `/healthz`。运行 `railway up` 部署。容器从 `RAILWAY_PUBLIC_DOMAIN` 和 `RAILWAY_VOLUME_MOUNT_PATH` 获取站点域名和数据目录。时区默认是 `Asia/Shanghai`，可用 `TZ` 调整。其他 Docker 平台可设置 `LIFEOS_PUBLIC_DOMAIN`（不带 `https://`）和 `LIFEOS_DATA_DIR`（容器内的持久卷路径），由平台提供 HTTPS。

4. 用手机和电脑打开生成的 HTTPS 地址。确认未登录时站点要求身份验证，再以 `lifeos` 和刚设置的密码登录。在手机新增一条测试记录，刷新电脑页面确认可见，再重启云服务核对记录仍在。迁移旧资料时，先在 Windows 版「数据与设置」导出 `.lifeos`，然后在云端预览并确认恢复。

Railway 免费计划有 0.5 GB 持久卷和每月 1 美元用量额度，空闲时服务会休眠，额度用完会暂停。需要常驻时可用每月 5 美元的 Hobby 计划，含 5 美元用量，超额另计。[Railway 计划说明](https://docs.railway.com/pricing/free-plan)

## 开发与验证

在 Windows 上打开 PowerShell 并进入仓库根目录。需要 Python 3.12 或更新版本，以及 Node.js 20.x（至少 20.19）或 22.12 及以上版本。

```powershell
.\scripts\setup.ps1
.\scripts\test.ps1
.\scripts\build.ps1
```

首次创建 `.venv` 时，可用 `.\scripts\setup.ps1 -Python <解释器路径>` 指定 Python。浏览器测试依次尝试 Chrome、Edge 和 Playwright Chromium。可用 `.\.venv\Scripts\python.exe -m playwright install chromium` 安装 Chromium。

- [test.ps1](scripts/test.ps1) 运行类型检查、前端构建、Python 测试和浏览器测试。安装 Caddy 并加入 `PATH` 后，Python 测试也会验证真实的网页入口。
- [test.sh](scripts/test.sh) 在 Linux 和 macOS 上运行同样的检查。首次运行前，用 Python 3.12 或更新版本在仓库根目录创建 `.venv`，运行 `.venv/bin/python -m pip install -r requirements-dev.txt` 和 `npm --prefix frontend ci`，再用 `.venv/bin/python -m playwright install --with-deps chromium` 安装 Chromium 及其系统依赖。
- [build.ps1](scripts/build.ps1) 生成 `dist/LifeOS/LifeOS.exe`，复制使用说明，并在隔离资料目录和仅允许本地请求的浏览器中验证发布包。若默认成品正在运行，可用 `-Milestone M7` 等 `M1` 至 `M8` 的值输出到 `dist/<里程碑>/LifeOS/`。
- 使用 x64 Python 和 [Inno Setup 6.3 或更新的 6.x 版本](https://jrsoftware.org/isdl.php)，运行 `.\scripts\build.ps1 -Installer` 生成 `dist/LifeOS-Windows-x64-Setup.exe`，同时验证安装、覆盖安装和卸载。可用 `-InnoCompiler <ISCC.exe 路径>` 指定编译器。
- Windows 安装包默认查询本项目的生产站点。自建发布可用 `-WindowsVersion`、`-UpdateOrigin` 和 `-UpdateRepository` 指定 Windows 版本、HTTPS 来源和 GitHub 仓库。Windows 更新接口复用 Android 已配置的 GitHub 发布读取凭据，仅公开最新 Windows 版本号。
- 在私有仓库运行 **Windows installer** 工作流并填写递增的三段式版本号。工作流会验证安装包，并将带版本号的文件添加到 `lifeos-windows-updates` Release。每个版本使用独立文件名，Android 的最新版继续使用原有渠道。

构建前端后，从源码启动也可使用独立的资料目录和端口。

```powershell
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe launcher.py --port 8875 --data-dir .\build\dev-data
```

代码入口、协作规则和组件规范见 [AGENTS.md](AGENTS.md)。

## Windows 发布验收

以下脚本使用 `dist/LifeOS/LifeOS.exe`，先执行默认构建。

- 断开 Windows 的所有网络适配器后运行 `.\scripts\verify-offline.ps1`。传入 `-WaitSeconds` 可在断网前启动并等待。[verify-offline.ps1](scripts/verify-offline.ps1)
- 运行 `.\scripts\verify-reboot.ps1 -Mode Prepare`，重启 Windows 后运行 `.\scripts\verify-reboot.ps1 -Mode Verify`。重复验收时，用 `-StateDir` 选一个新目录，两步使用同一路径。[verify-reboot.ps1](scripts/verify-reboot.ps1)
