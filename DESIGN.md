# 前端界面设计规范

本文件是 LifeOS 前端开发、组件开发与 UI 优化任务的强制约束。新增或修改界面前先读本规范，完成后按第 8 节在真实浏览器里验收。

唯一来源有三处，其他地方不再定义同类内容：

- 颜色、尺寸、圆角、阴影、动效：[tokens.css](frontend/src/styles/tokens.css)
- 界面组件：[components/ui](frontend/src/components/ui)
- 界面文字：[locales](frontend/src/locales)

## 1. 布局与信息

- 禁止大框套小框，禁止嵌套卡片与多余分割线。
- 禁止标语、副标题和没有实际功能的解释文字。用对齐和间距区分层级。
- 保留必要的表单标签、操作反馈、错误提示和无障碍说明。
- 一个页面只有一种结构：页面标题（右侧是时间切换或主操作）、面板、面板里的行列表。同类内容在各页用同一个组件。
- 首页上方是今日事项，下方是板块入口。每个板块一张同尺寸卡片，顺序与侧栏一致，不因有无数据改变位置或大小。
- 新功能模块需经用户确认。

## 2. 视觉与色彩

- 参考 Apple 系统应用的简洁风格和 Liquid Glass 材质。玻璃用在控件与界面框架上：按钮、分段控件、顶栏、侧栏、底栏、首页板块卡片、菜单和对话框。承载内容的面板素净、不透明。
- 90% 面积用中性色，强调色只标出主操作、当前项和关键数据，同一时间只有一种。
- 禁止装饰性渐变、高饱和色和霓虹色。渐变只用于玻璃边缘的高光。
- 颜色只引用语义变量，不写色值：

| 用途 | 变量 | 对应类 |
| --- | --- | --- |
| 主文字、次要、弱化 | `--foreground` / `--muted-foreground` / `--faint-foreground` | `text-foreground` 等 |
| 页面底、面板、次级底、弹层 | `--background` / `--card` / `--muted` / `--popover` | `bg-card` 等 |
| 悬停、选中、按下 | `--accent` / `--accent-selected` / `--accent-pressed` | `bg-accent` 等 |
| 强调色填充及其上的文字 | `--primary` / `--primary-foreground` | `bg-primary` |
| 强调色文字、图标、描边、进度 | `--primary-ink`，浅底 `--primary-soft` | `text-primary-ink` |
| 增长 | `--positive`，不随主题色变化 | `text-positive` |
| 错误与删除 | `--destructive` / `--destructive-fill` / `--destructive-soft` | `text-destructive` |

变量名沿用 shadcn/ui，用 shadcn-vue 命令行添加的组件会直接使用这套外观。Tailwind 自带的颜色、圆角、字号和阴影已关闭，`text-blue-500`、`rounded-xl` 这类写法不生效。

### 深色模式

- 默认跟随系统，也可在「数据与设置 → 外观」选择，只保存在当前浏览器或桌面运行环境（`lifeos:theme`）。
- 深色是同一套变量重新取值，不是反色：面板比页面底亮一级并加发丝线，玻璃改为半透明白，投影改为黑色。
- 强调色分两种用途：白字下的填充用较深的颜色，文字、图标和进度条用较浅的颜色。
- 每种主题色下，各级文字在各种底色（含行的悬停底色）上的对比度不低于 4.5:1，由 `tests/browser_theme.py` 校验。
- 系统要求降低透明度时，毛玻璃换成不透明底色。

### 主题色

六种预设：墨绿（默认）、青碧、靛蓝、暮紫、琥珀、石墨，保存在 `lifeos:accent`。色值只写在 `tokens.css` 的主题色段，每种只设浅色填充、深色填充和深色文字，浅底、描边和光晕由 `color-mix()` 调出。调色原则是深而不艳，分量与墨绿一致。红色和粉色留给错误与删除，不提供任意取色。

## 3. 间距、圆角与尺寸

### 6px 间距

- 所有间距是 6px 的整数倍。Tailwind 的单位已设为 6px：`p-1` 是 6px，`gap-2` 是 12px，`h-7` 是 42px。不写 `p-0.5` 这类半步。
- 同一容器四边的内边距相等，用变量表示：面板 24px（手机 18px）、卡片 18px、弹层 6px、页边距 36px（手机 18px）。
- 层级越外，间距越大：文字与图标 6px，同组控件 12px，面板内各块 18px，面板之间 24px（手机 18px）。
- 行列表按文字与面板标题对齐。行的上下左右各留 12px，悬停底色因此向外伸出，四边都停在离面板边缘 12px 的位置。
- 不受此限的只有线宽、图标笔画和投影。

### 同心圆角

圆角从里往外推算：**外圆角 = 内圆角 + 两者之间的内边距**。

| 变量 | 算法 | 桌面 | 手机 |
| --- | --- | --- | --- |
| `--radius-control` | 输入框、菜单项 | 12px | 12px |
| `--radius-popover` | 12 + 弹层内边距 6 | 18px | 18px |
| `--radius-card` | 12 + 卡片内边距 18 | 30px | 30px |
| `--radius-panel` | 12 + 面板内边距 | 36px | 30px |
| `--radius-row` | 面板圆角 − 12 | 24px | 18px |

- 按钮、标签、导航项和分段控件用胶囊形 `rounded-full`，内外都是胶囊时天然同心。
- 圆角矩形使用连续圆角（`corner-shape: superellipse(1.25)`），在 `base.css` 统一设置；胶囊和圆保持正圆弧。不支持的浏览器退回普通圆角。

### 尺寸

- 控件高度：紧凑 36px，默认 42px，主录入行 48px。触屏上三种都是 48px。同一行只用一种高度。
- 行内图标按钮看起来是 36px，触屏上的可点范围由 `hit-area` 扩到 48px，布局不变。
- 顶栏 60px，侧栏展开 216px、收起 60px，手机底栏 60px。内容最大宽度 1120px。
- 断点只有两个：`md` 768px 切换手机与桌面布局，`lg` 1024px 起列表和详情并排。

## 4. 字体与图标

- 字体用随应用打包的 Geist，中文依次回退到 PingFang SC、Microsoft YaHei UI、Microsoft YaHei。
- 字号只用下列几级。标题字重 600，正文 400 或 500，数字用等宽数字。

| 类 | 字号 / 行高 | 用途 |
| --- | --- | --- |
| `text-micro` | 12 / 18 | 图表刻度、底栏标签 |
| `text-caption` | 13 / 18 | 说明、字段名、行的第二行 |
| `text-body` | 14 / 24 | 正文、行标题、按钮 |
| `text-lead` | 16 / 24 | 手机面板里的选项 |
| `text-heading` | 20 / 30 | 面板标题、一般数字 |
| `text-display` | 28–36 / 42 | 页面标题 |
| `text-figure` | 30–42 / 48 | 每页最重要的一个数字 |

- 图标使用 [Kubai Icons](https://www.npmjs.com/package/kubai-icons-vue)，只在 [icons.ts](frontend/src/components/ui/icon/icons.ts) 按用途命名后导出，页面写 `<Icon name="trash" />`。默认 18px，笔画恒为 1.5px；当前导航项用填充版。
- 不混用其他图标库，不用 Emoji 代替图标。

## 5. 组件

界面由 [components/ui](frontend/src/components/ui) 中的组件组成，写法遵循 shadcn-vue：每个组件一个目录，由 `index.ts` 导出，样式变体用 `cva`，行为和无障碍来自 [Reka UI](https://reka-ui.com)。页面不直接使用 `reka-ui`、图标包、原生 `<select>` 和 `<dialog>`。缺少的样式先加进组件，不在页面里单独写一份。

| 组件 | 用途 |
| --- | --- |
| `Button` / `IconButton` / `TextLink` | 主操作 `primary`（每个区域最多一个）、次要 `secondary`、弱 `ghost`、删除 `destructive`。图标按钮必须有 `label`，同时用作提示文字。`TextLink` 前往相关记录 |
| `Panel` / `PageHeader` / `PeriodNav` | 面板、页面标题、日期或年份的前后切换 |
| `RowList` / `Row` / `RowActions` | 记录列表。桌面端悬停或聚焦时显示操作图标，触屏合并成一个「更多」按钮 |
| `Dialog` / `FormDialog` | 桌面端居中，手机端是可下滑关闭的底部面板。新建和编辑整条记录用 `FormDialog` |
| `Popover` / `DropdownMenu` / `Tooltip` | 就近的小范围操作、菜单、图标说明 |
| `Field` / `Input` / `Textarea` / `Select` / `Checkbox` / `Switch` / `SegmentedControl` / `DatePicker` / `DurationInput` / `FileInput` | 表单。`Field` 负责名称、说明和错误。立即生效的开关用 `Switch`，随表单保存的用 `Checkbox`，2–4 个短选项用 `SegmentedControl` |
| `AsyncContent` / `Skeleton` / `EmptyState` | 载入中、失败重试、没有内容 |
| `Stat` / `Facts` / `Progress` / `TaskProgress` / `TrendChart` | 数字、属性、进度、趋势 |
| `confirm()` / `toast()` | 确认和操作结果，全局各有一个出口 |

业务组件（事项行、关联记录、列表与详情）在 `components/` 下，由上述组件组合而成。

## 6. 交互

### 反馈

- 勾选、切换状态和添加事项点击后当场显示结果，保存在后台进行；失败时退回原状并说明原因。
- 能撤销的操作直接执行，用 `toast()` 说明结果并提供「撤销」，例如改期和解除关联。
- 删除一条记录在按钮旁边确认；会连带影响其他记录的删除用对话框写明影响。默认聚焦「取消」。
- 载入超过片刻才显示骨架屏。重新读取时保留原有内容。
- 空状态写明现状并给出第一步操作。

### 表单

- 新建和编辑整条记录用 `FormDialog`。只改一个日期用 `DatePopover`，点一下就保存。
- 打开时聚焦第一个输入框，关闭后焦点回到原来的按钮。单行输入框按 Enter、任何位置按 Ctrl/⌘+Enter 保存。
- 改过内容再关闭，先问「放弃未保存的内容？」。保存失败时弹窗不关，错误显示在弹窗里。
- 必填和格式错误显示在对应字段下方，不用浏览器自带的气泡。

### 导航

- 桌面端用可折叠侧栏，`≥1280px` 默认展开，768–1279px 默认收起，用户的选择保存在本机。`Ctrl/⌘+B` 切换。收起时图标位置不动。
- 手机端用悬浮玻璃底栏：首页、计划、新建、健康、更多。向下滚动时收成一个小胶囊，向上滚动、点它或用键盘聚焦时展开。再点当前页回到顶部。
- 选中的记录、日期和年份写进地址。`1024px` 以下，列表和详情分成前后两屏。
- 浏览器和安卓的返回先关闭最上层的弹层，再离开页面。

### 触屏与无障碍

- 可点范围不小于 48×48px，不依赖悬停；悬停样式只在有鼠标的设备上生效。
- 手机输入框字号 16px，避免 iOS 自动放大。底栏、底部面板、提示以及横屏时的顶栏和侧栏避开安全区域。
- 所有操作可用键盘完成，焦点环清楚。弹层打开时焦点留在里面，关闭后回到原处。
- 动效时长：悬停和按下 120ms，一般 200ms，弹出 300ms，大面积移动 480ms。系统要求减少动态效果时不再移动，只保留状态变化。
- 新增多级菜单时，需要有开启和关闭延时以及安全三角区；没有实际需要不增加菜单层级。

## 7. 语言

- 支持简体中文和英文。默认跟随浏览器或系统，可在「数据与设置 → 外观」选择（`lifeos:locale`）。
- 界面文字全部写在 `frontend/src/locales`，用 `t('…')` 读取。`zh-CN` 决定有哪些键，其他语言缺键时类型检查不通过。英文在选用时才载入。
- 日期、数字、金额和时长用 [format.ts](frontend/src/i18n/format.ts)，不自行拼接。判断「今天」以服务器返回的日期为准。
- 后端用中文返回错误，英文对照在 `locales/en/server.ts`。新增后端消息时补上英文，`tests/test_frontend_sources.py` 会检查。
- 用户输入的内容不翻译。由程序起名的记录（例如联系人跟进）按创建时的界面语言命名。
- 增加一种语言：复制 `locales/en`，翻译后在 `i18n/index.ts` 的 `loaders` 和设置页的语言选项里登记。

## 8. 验收

- 以真实浏览器的画面为准，不凭代码判断。检查对齐、换行、留白与遮挡，发现问题修复后重新截图。
- 检查 `1440×900`、`1024×768`、`768×1024`、`390×844` 和 `320×720`，浅色与深色、中文与英文。
- 下列规则有自动检查，改动后运行对应测试：

| 规则 | 测试 |
| --- | --- |
| 间距是 6px 的整数倍、圆角同心、连续圆角 | `tests/browser_design_system.py` |
| 颜色只来自变量、底层库只在组件库中使用、后端消息都有英文 | `tests/test_frontend_sources.py` |
| 英文界面不出现中文、切换语言立即生效 | `tests/browser_language.py` |
| 文字对比度、外观与主题色 | `tests/browser_theme.py`、`tests/browser_appearance.py` |
| 导航、横向滚动、触控范围 | `tests/browser_responsive_navigation.py`、`tests/browser_row_actions.py` |

- 截图与结论记录在 [docs/ui-review.md](docs/ui-review.md)。
