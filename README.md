# LifeOS

LifeOS 是 Windows 上离线运行的个人生活管理工具。浏览器中的「今日计划」汇集当天事项、运动安排和月底盘点，首页「板块入口」可直达年度计划、事业、健康、财富等模块。

## 使用发布包

保留整个 `LifeOS` 文件夹，双击 `LifeOS.exe`。默认浏览器会打开 `http://127.0.0.1:8765/`。资料保存在当前 Windows 用户的 `%LOCALAPPDATA%\LifeOS\lifeos.sqlite3`。更新、备份、恢复和重置步骤见 [Windows 使用说明](USER_GUIDE.txt)。

## 开发与验证

在 Windows 上打开 PowerShell 并进入仓库根目录。需要 Python 3.12 或更新版本，以及 Node.js 20.x（至少 20.19）或 22.12 及以上版本。

```powershell
.\scripts\setup.ps1
.\scripts\test.ps1
.\scripts\build.ps1
```

首次创建 `.venv` 时，可用 `.\scripts\setup.ps1 -Python <解释器路径>` 指定 Python。浏览器测试依次尝试 Chrome、Edge 和 Playwright Chromium。可用 `.\.venv\Scripts\python.exe -m playwright install chromium` 安装 Chromium。

- [test.ps1](scripts/test.ps1) 运行类型检查、Python 测试、前端构建和浏览器测试。
- [build.ps1](scripts/build.ps1) 生成 `dist/LifeOS/LifeOS.exe`，复制使用说明，并在隔离资料目录和仅允许本地请求的浏览器中验证发布包。若默认成品正在运行，可用 `-Milestone M7` 等 `M1` 至 `M8` 的值输出到 `dist/<里程碑>/LifeOS/`。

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
