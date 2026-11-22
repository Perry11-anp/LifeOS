# LifeOS

LifeOS 是在 Windows 上通过浏览器离线使用的本地生活管理工具。首页汇集当天事项，可从事项返回目标、项目、联系人、练习或运动。在各模块可以维护年度计划、月度财富、健康、学习、爱好和重要时刻。

## 本地使用

保留 `LifeOS.exe` 所在的整个发布目录，双击其中的 `LifeOS.exe`。启动器会在默认浏览器打开 `http://127.0.0.1:8765`。再次双击会打开同一个本地服务。关闭浏览器后服务仍会运行，如需结束服务可在任务管理器中结束 `LifeOS.exe` 进程。更新成品前请先结束上一版本的服务。记录保存在当前 Windows 用户的 `%LOCALAPPDATA%\LifeOS\lifeos.sqlite3`。

在「数据与设置」可导出和恢复 `.lifeos` 备份。恢复前会显示导出时间，确认后替换当前资料。详细操作见 [发布包使用说明](USER_GUIDE.txt)。

## 开发与验证

在仓库根目录使用 PowerShell。开发机需要 Python 3.12 或更新版本，以及 Node.js 22.12 或更新版本。

```powershell
.\scripts\setup.ps1
.\scripts\test.ps1
.\scripts\build.ps1
```

若 PATH 中的 `python` 是较旧版本，可通过 `setup.ps1 -Python <新版 Python 路径>` 指定解释器。浏览器测试会尝试使用本机 Chrome 或 Edge，也可用 `.\.venv\Scripts\python.exe -m playwright install chromium` 安装测试浏览器。

测试使用临时数据目录。测试脚本运行类型检查、SQLite 和 HTTP 测试以及浏览器流程。构建脚本生成 Windows 成品，并限制测试浏览器只访问本地服务，验证两个启动进程复用一个实例、刷新和重开后可继续编辑同一条记录。

可用 `.\scripts\build.ps1 -Milestone M2` 将成品输出到 `dist/M2/LifeOS/`，适合当前成品仍在运行时构建下一版。

后续功能和验收顺序见 [开发计划](DEVELOPMENT_PLAN.md) 和 [产品需求](PRD.md)。
