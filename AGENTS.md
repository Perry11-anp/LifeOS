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
| 板块页、记录页、侧边预览与正文 | [ModulePage.vue](frontend/src/page/ModulePage.vue)、[RecordPage.vue](frontend/src/page/RecordPage.vue)、[RecordPeek.vue](frontend/src/page/RecordPeek.vue)、[PageLayout.vue](frontend/src/page/PageLayout.vue)、[RichText.vue](frontend/src/page/RichText.vue)、[pages.ts](frontend/src/page/pages.ts) | [pages.py](backend/pages.py) |
| 数据库视图、字段与视图设置 | [collection.ts](frontend/src/collection/collection.ts)、[CollectionView.vue](frontend/src/collection/CollectionView.vue)、[views/](frontend/src/collection/views) | [settings.py](backend/settings.py) |
| 首页事项、板块入口、来源返回 | [HomeView.vue](frontend/src/views/HomeView.vue)、[HomeSummaries.vue](frontend/src/components/HomeSummaries.vue)、[home-source.ts](frontend/src/home-source.ts)、[api.ts](frontend/src/api.ts) | [plan_api.py](backend/plan_api.py)、[database.py](backend/database.py)、[action_links.py](backend/action_links.py) |
| 人生理想、年度与月目标、刻意练习 | [modules/dreams](frontend/src/modules/dreams/collection.ts)、[modules/annual-plan](frontend/src/modules/annual-plan/collection.ts)、[modules/practice](frontend/src/modules/practice/collection.ts)、[planning.ts](frontend/src/planning.ts) | [plan_api.py](backend/plan_api.py)、[planning.py](backend/planning.py) |
| 事业发展 | [modules/career](frontend/src/modules/career/collection.ts)、[career.ts](frontend/src/career.ts) | [career.py](backend/career.py) |
| 健康管理 | [HealthView.vue](frontend/src/views/HealthView.vue)、[health.ts](frontend/src/health.ts) | [health.py](backend/health.py) |
| 财富管理 | [WealthView.vue](frontend/src/views/WealthView.vue)、[wealth.ts](frontend/src/wealth.ts) | [wealth.py](backend/wealth.py) |
| 终身学习、兴趣爱好、重要时刻 | [modules/learning](frontend/src/modules/learning/collection.ts)、[HobbiesView.vue](frontend/src/views/HobbiesView.vue)、[MomentsView.vue](frontend/src/views/MomentsView.vue)、[library.ts](frontend/src/library.ts) | [library.py](backend/library.py) |
| 数据迁移、备份、重置和偏好设置 | [SettingsView.vue](frontend/src/views/SettingsView.vue)、[settings.ts](frontend/src/settings.ts) | [database.py](backend/database.py)、[backup.py](backend/backup.py)、[settings.py](backend/settings.py) |

Python 单元和接口测试位于 `tests/test_*.py`，Playwright 流程位于 `tests/browser_*.py`。浏览器隔离与本地服务辅助代码在 [e2e_support.py](tests/e2e_support.py)，成品验收在 [windows_release.py](tests/windows_release.py)。项目动效技能入口见 [Motion Prompt](.agents/skills/motion-prompt/SKILL.md)。

## 业务约定

- 首页与来源模块共用同一条行动记录。一般行动可变更来源，练习可同时关联技能和月目标。完成或更正练习时更新原行动及其结果。重复运动用安排和原定日期识别单次记录，月底盘点按年月归集。
- 月度和年度任务进度按有关联的已安排事项统计。年度目标是否达成由实际数量或手动完成状态决定。在测试中分别覆盖任务进度和目标成果。
- 月度收支区分空值与零。资产负债草稿和已确认盘点独立保存，年末净资产与同比使用已确认的十二月余额。
- 应用仅监听本机回环地址，页面和静态资源随发布包提供。SQLite 保存数据、设置与作品图片。恢复先校验备份，再经确认以事务替换数据。改动涉及迁移、关联或事务时，覆盖相应的旧库升级、关联一致性或失败回滚场景。

## 界面与共享组件

- 界面遵循 [DESIGN.md](DESIGN.md) 的 Notion 式规范：中性灰阶加单一蓝色强调色，不使用毛玻璃与模糊。颜色、字号、间距和动效只引用 [tokens.css](frontend/src/design/tokens.css) 中的变量；尚未迁移的页面继续使用 [styles.css](frontend/src/styles.css) 的共享类名，并在 [planning.css](frontend/src/planning.css) 复用规划表单和记录布局，直到对应板块迁移到通用组件。网页端和桌面端使用可折叠侧栏，手机端使用底部标签栏及新建面板，各端保留键盘操作。
- 改版按板块逐个迁移到通用的页面、数据库与基础组件，迁移时在同一阶段删除该板块的旧视图与旧样式，并记录前端代码行数的变化。除 TipTap 外不新增依赖。
- 已迁移的板块在 `frontend/src/modules/<板块>/collection.ts` 用 `defineCollection` 声明字段、视图和读写接口，由 [ModulePage.vue](frontend/src/page/ModulePage.vue) 渲染板块页、数据库、侧边预览和记录页；一个板块可有多个数据库，其余数据库的记录页在 `path` 下，例如 `/annual-plan/month-goals/5`。关联其他记录用 `relation` 或 `select` 字段的 `choices`，指向本记录的记录列表用 `links` 字段，带 `link` 时由 [LinkedRecords.vue](frontend/src/collection/LinkedRecords.vue) 关联和解除。其余板块独有的交互写成字段编辑器，经字段的 `editor` 接入，例如年度成果的 [GoalOutcome.vue](frontend/src/modules/annual-plan/GoalOutcome.vue)。编辑器里的子记录列表共用 `styles.css` 的 `.property-*` 样式，写入经 [focus.ts](frontend/src/ui/focus.ts) 的 `useChange` 逐次执行并在完成后重新读取。
- 事项展示与编辑复用 [ActionRow.vue](frontend/src/components/ActionRow.vue)、[ActionLinkPicker.vue](frontend/src/components/ActionLinkPicker.vue) 和 [ActionSourceEditor.vue](frontend/src/components/ActionSourceEditor.vue)。从每日计划打开详情时复用 [HomeSourceLink.vue](frontend/src/components/HomeSourceLink.vue) 与 [HomeSourceReturn.vue](frontend/src/components/HomeSourceReturn.vue)，返回时恢复日期、滚动位置和焦点。
- 任务计数使用 [TaskProgress.vue](frontend/src/components/TaskProgress.vue) 的条形或环形样式，并保留可读的进度文本。已迁移板块的删除走记录「⋯」菜单里的 `deleteRecord`（[collection.ts](frontend/src/collection/collection.ts)），经 [confirm.ts](frontend/src/ui/confirm.ts) 确认并用 [toast.ts](frontend/src/ui/toast.ts) 播报结果；未迁移的页面继续复用 [DeleteRecordButton.vue](frontend/src/components/DeleteRecordButton.vue) 的居中确认对话框。两者都默认聚焦取消，提交期间防止重复操作，失败时显示错误，删除后由 [focus.ts](frontend/src/ui/focus.ts) 把焦点移到相邻一行。图标按钮的提示写在 `data-tooltip` 上，由 [tooltip.ts](frontend/src/ui/tooltip.ts) 统一显示。
