# LifeOS 协作指南

## 提交与验证

- 每个完成的独立改动创建对应的 Git commit，便于追踪和回滚。
- 按影响范围验证，行为变化应有相应的测试覆盖。文档和注释检查内容、链接及格式，局部界面修改检查受影响的页面、交互和布局，局部逻辑修改运行相关单元或接口测试。
- 涉及数据迁移、跨模块关联、共享基础设施、发布或影响范围不明确时，在仓库根目录运行全量测试：Windows 用 [test.ps1](scripts/test.ps1)，Linux 和 macOS 用 [test.sh](scripts/test.sh)。
- 发布验证使用 [Windows 构建脚本](scripts/build.ps1)。环境配置及断网、重启验收命令见 [README](README.md)。写入和恢复测试使用临时数据目录。
- 交付时说明验证结果、未完成的检查及原因。

## 代码索引

按任务涉及的模块查阅相关文件。跨模块变更时检查对应的数据流和依赖。

| 要找的功能 | 前端 | 后端 |
| --- | --- | --- |
| 启动、主导航和布局 | [App.vue](frontend/src/App.vue)、[router.ts](frontend/src/router.ts) | [launcher.py](launcher.py)、[server.py](backend/server.py) |
| 首页事项、板块入口、来源返回 | [HomeView.vue](frontend/src/views/HomeView.vue)、[HomeSummaries.vue](frontend/src/components/HomeSummaries.vue)、[home-source.ts](frontend/src/home-source.ts)、[api.ts](frontend/src/api.ts) | [plan_api.py](backend/plan_api.py)、[database.py](backend/database.py)、[action_links.py](backend/action_links.py) |
| 人生理想、年度与月目标、刻意练习 | [DreamsView.vue](frontend/src/views/DreamsView.vue)、[AnnualPlanView.vue](frontend/src/views/AnnualPlanView.vue)、[PracticeView.vue](frontend/src/views/PracticeView.vue)、[planning.ts](frontend/src/planning.ts) | [plan_api.py](backend/plan_api.py)、[planning.py](backend/planning.py) |
| 事业发展 | [CareerView.vue](frontend/src/views/CareerView.vue)、[career.ts](frontend/src/career.ts) | [career.py](backend/career.py) |
| 健康管理 | [HealthView.vue](frontend/src/views/HealthView.vue)、[health.ts](frontend/src/health.ts) | [health.py](backend/health.py) |
| 财富管理 | [WealthView.vue](frontend/src/views/WealthView.vue)、[wealth.ts](frontend/src/wealth.ts) | [wealth.py](backend/wealth.py) |
| 终身学习、兴趣爱好、重要时刻 | [LearningView.vue](frontend/src/views/LearningView.vue)、[HobbiesView.vue](frontend/src/views/HobbiesView.vue)、[MomentsView.vue](frontend/src/views/MomentsView.vue)、[library.ts](frontend/src/library.ts) | [library.py](backend/library.py) |
| 数据迁移、备份、重置和首页偏好 | [SettingsView.vue](frontend/src/views/SettingsView.vue)、[settings.ts](frontend/src/settings.ts) | [database.py](backend/database.py)、[backup.py](backend/backup.py)、[settings.py](backend/settings.py) |

Python 单元和接口测试位于 `tests/test_*.py`，Playwright 流程位于 `tests/browser_*.py`。浏览器隔离与本地服务辅助代码在 [e2e_support.py](tests/e2e_support.py)，成品验收在 [windows_release.py](tests/windows_release.py)。项目动效技能入口见 [Motion Prompt](.agents/skills/motion-prompt/SKILL.md)。

## 业务约定

- 首页与来源模块共用同一条行动记录。一般行动可变更来源，练习可同时关联技能和月目标。完成或更正练习时更新原行动及其结果。重复运动用安排和原定日期识别单次记录，月底盘点按年月归集。
- 月度和年度任务进度按有关联的已安排事项统计。年度目标是否达成由实际数量或手动完成状态决定。在测试中分别覆盖任务进度和目标成果。
- 月度收支区分空值与零。资产负债草稿和已确认盘点独立保存，年末净资产与同比使用已确认的十二月余额。
- 应用仅监听本机回环地址，页面和静态资源随发布包提供。SQLite 保存数据、设置与作品图片。恢复先校验备份，再经确认以事务替换数据。改动涉及迁移、关联或事务时，覆盖相应的旧库升级、关联一致性或失败回滚场景。界面已从 Notion 式改版回退到毛玻璃版，但后端保留第 11 次迁移和 [pages.py](backend/pages.py) 的页面与视图设置接口，让改版期间升级过的数据库仍能打开；不要删除这次迁移。

## 界面与共享组件

- 在 [styles.css](frontend/src/styles.css) 复用全局颜色、间距、按钮及焦点样式，在 [planning.css](frontend/src/planning.css) 复用规划表单和记录布局。遵循 [DESIGN.md](DESIGN.md) 的多端导航规则，网页端和桌面端使用可折叠侧栏，手机端使用底部导航及新建面板，各端保留键盘操作。顶栏、侧栏、首页概览与板块卡片以及删除对话框和表单弹窗使用毛玻璃，模糊不可用时保留不透明底色。日常录入区使用不透明底色。
- 事项展示与编辑复用 [ActionRow.vue](frontend/src/components/ActionRow.vue)、[ActionLinkPicker.vue](frontend/src/components/ActionLinkPicker.vue) 和 [ActionSourceEditor.vue](frontend/src/components/ActionSourceEditor.vue)。从每日计划打开详情时复用 [HomeSourceLink.vue](frontend/src/components/HomeSourceLink.vue) 与 [HomeSourceReturn.vue](frontend/src/components/HomeSourceReturn.vue)，返回时恢复日期、滚动位置和焦点。
- 任务计数使用 [TaskProgress.vue](frontend/src/components/TaskProgress.vue) 的条形或环形样式，并保留可读的进度文本。删除记录复用 [DeleteRecordButton.vue](frontend/src/components/DeleteRecordButton.vue) 的居中确认对话框，默认聚焦取消，提交期间防止重复操作，失败时显示错误。新建和编辑整条记录、填写练习或运动结果复用 [FormDialog.vue](frontend/src/components/FormDialog.vue)：桌面端居中，手机端从底部滑出；有未保存的内容时，关闭前先确认。
