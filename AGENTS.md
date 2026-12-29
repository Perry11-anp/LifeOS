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
| 启动、主导航和布局 | [App.vue](frontend/src/App.vue)、[router.ts](frontend/src/router.ts)、[components/shell](frontend/src/components/shell) | [launcher.py](launcher.py)、[server.py](backend/server.py) |
| 首页事项、板块入口、来源返回 | [HomeView.vue](frontend/src/views/HomeView.vue)、[HomeSummaries.vue](frontend/src/components/HomeSummaries.vue)、[home-source.ts](frontend/src/home-source.ts)、[api.ts](frontend/src/api.ts) | [plan_api.py](backend/plan_api.py)、[database.py](backend/database.py)、[action_links.py](backend/action_links.py) |
| 人生理想、年度与月目标、刻意练习 | [DreamsView.vue](frontend/src/views/DreamsView.vue)、[AnnualPlanView.vue](frontend/src/views/AnnualPlanView.vue)、[PracticeView.vue](frontend/src/views/PracticeView.vue)、[planning.ts](frontend/src/planning.ts) | [plan_api.py](backend/plan_api.py)、[planning.py](backend/planning.py) |
| 事业发展 | [CareerView.vue](frontend/src/views/CareerView.vue)、[career.ts](frontend/src/career.ts) | [career.py](backend/career.py) |
| 健康管理 | [HealthView.vue](frontend/src/views/HealthView.vue)、[health.ts](frontend/src/health.ts) | [health.py](backend/health.py) |
| 财富管理 | [WealthView.vue](frontend/src/views/WealthView.vue)、[wealth.ts](frontend/src/wealth.ts) | [wealth.py](backend/wealth.py) |
| 成功日记 | [JournalView.vue](frontend/src/views/JournalView.vue)、[JournalForm.vue](frontend/src/components/JournalForm.vue)、[journal.ts](frontend/src/journal.ts)、[journal-drafts.ts](frontend/src/journal-drafts.ts) | [library.py](backend/library.py) |
| 终身学习、兴趣爱好、重要时刻 | [LearningView.vue](frontend/src/views/LearningView.vue)、[HobbiesView.vue](frontend/src/views/HobbiesView.vue)、[MomentsView.vue](frontend/src/views/MomentsView.vue)、[library.ts](frontend/src/library.ts) | [library.py](backend/library.py) |
| 数据迁移、备份、重置、首页偏好、外观与语言 | [SettingsView.vue](frontend/src/views/SettingsView.vue)、[settings.ts](frontend/src/settings.ts)、[theme.ts](frontend/src/theme.ts)、[i18n](frontend/src/i18n) | [database.py](backend/database.py)、[backup.py](backend/backup.py)、[settings.py](backend/settings.py) |

Python 单元和接口测试位于 `tests/test_*.py`，Playwright 流程位于 `tests/browser_*.py`。浏览器隔离与本地服务辅助代码在 [e2e_support.py](tests/e2e_support.py)，成品验收在 [windows_release.py](tests/windows_release.py)。项目动效技能入口见 [Motion Prompt](.agents/skills/motion-prompt/SKILL.md)。

## 业务约定

- 首页与来源模块共用同一条行动记录。一般行动可变更来源，练习可同时关联技能和月目标。完成或更正练习时更新原行动及其结果。重复运动用安排和原定日期识别单次记录，月底盘点按年月归集。
- 月度和年度任务进度按有关联的已安排事项统计。年度目标是否达成由实际数量或手动完成状态决定。在测试中分别覆盖任务进度和目标成果。
- 月度收支区分空值与零。资产负债草稿和已确认盘点独立保存，年末净资产与同比使用已确认的十二月余额。
- 应用仅监听本机回环地址，页面和静态资源随发布包提供。SQLite 保存数据、设置与作品图片。恢复先校验备份，再经确认以事务替换数据。改动涉及迁移、关联或事务时，覆盖相应的旧库升级、关联一致性或失败回滚场景。界面已从 Notion 式改版回退到毛玻璃版，但后端保留第 11 次迁移和 [pages.py](backend/pages.py) 的页面与视图设置接口，让改版期间升级过的数据库仍能打开；不要删除这次迁移。
- 成功日记一天一篇。首页只读 `/api/journal-summary`，不取也不显示日记内容；复制整篇时不带「其他」。没保存的内容按日期留在当前设备（`lifeos:journal-drafts`），保存、放弃、退出登录、重置或恢复备份后清除；草稿期间那一天在别处保存过，打开时合并两边。撤下这个功能时保留第 12 次迁移，否则升级过的数据库无法打开。

## 界面与共享组件

- 界面规则见 [DESIGN.md](DESIGN.md)。颜色、尺寸、圆角、阴影和动效只在 [tokens.css](frontend/src/styles/tokens.css) 取值，由 [theme.css](frontend/src/styles/theme.css) 交给 Tailwind；间距单位是 6px。
- 界面由 [components/ui](frontend/src/components/ui) 的组件组成（shadcn-vue 写法，底层是 Reka UI）。先在这里找现成组件，缺少的样式加进组件，不在页面里另写。图标在 [icons.ts](frontend/src/components/ui/icon/icons.ts) 登记后用 `Icon` 显示。
- 界面文字写在 [locales](frontend/src/locales)，中英文同时增加，日期和数字用 [format.ts](frontend/src/i18n/format.ts)。新增后端错误消息时，在 [server.ts](frontend/src/locales/en/server.ts) 补上英文。
- 事项展示与编辑复用 [ActionRow.vue](frontend/src/components/ActionRow.vue)、[ActionEditor.vue](frontend/src/components/ActionEditor.vue) 和 [ActionLinker.vue](frontend/src/components/ActionLinker.vue)，只改日期用 [DatePopover.vue](frontend/src/components/DatePopover.vue)，选取已有记录用 [RecordPicker.vue](frontend/src/components/RecordPicker.vue)。
- 从每日计划打开详情用 [HomeSourceLink.vue](frontend/src/components/HomeSourceLink.vue)，返回按钮是 [BackToPlan.vue](frontend/src/components/shell/BackToPlan.vue)，返回时恢复日期、滚动位置和焦点。
- 列表加详情的页面用 [MasterDetail.vue](frontend/src/components/MasterDetail.vue)，窄屏分成前后两屏。
- 页面读取和保存数据用 [records.ts](frontend/src/composables/records.ts)：`useRecords` 的 `apply` 和 `change` 先显示改动再保存，失败时退回；`useForm` 管理弹窗里的表单。新记录在服务器答复前使用 [new-records.ts](frontend/src/new-records.ts) 的临时编号，列表的 `key` 用 `recordKey`，比较编号用 `sameRecord`，这样换成正式编号时打开的内容不会关闭。删除用 [delete.ts](frontend/src/composables/delete.ts) 的 `confirmDelete`，会连带影响其他记录时改用大对话框。
- 任务计数用 `TaskProgress`，保留可读的进度文字。新建和编辑整条记录、填写练习或运动结果用 `FormDialog`：桌面端居中，手机端从底部滑出，有未保存的内容时关闭前先确认。
