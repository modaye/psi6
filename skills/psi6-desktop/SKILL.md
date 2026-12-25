---
name: psi6-desktop
description: >-
  Build Python desktop tools with the psi6 PySide6 SDK (App, TaskRunner,
  theme tokens, DesktopWindow, TitleBar, TrayIcon, StatusProgress) and enforce
  retained-mode widget lifecycle discipline (hide before destroy, slot reuse,
  model-signal updates). Use when creating or modifying psi6 apps, PySide6
  internal tools, batch GUIs, or when the user mentions psi6, QThread,
  QFileDialog, custom title bar, tray, desktop forms, or widget flicker/flash.
---

# psi6 桌面框架

用 `psi6` 的 **运行时、任务、主题、窗壳** 拼桌面程序，不要从 PySide6 重写基建。框架入口只从 `psi6` 导入（`from psi6 import App`）；控件从 `psi6.ui` 的模块导入，例如 `from psi6.ui.data_table import DataTable`。根包和 `psi6.runtime` 是懒加载，写成字面量 `from 模块 import 名字`，不要改回 `importlib.import_module(变量)`，也不要另写打包钩子。没有界面的任务直接 `from psi6.runtime.tasks import TaskRunner`。

**本仓库不提供 Excel/PDF 等业务模板。** 行业逻辑写在应用仓库；这里只提供可复用的运行时与通用壳。改外观优先构造参数，不够再子类覆盖钩子，不要改 `_` 私有实现。

视觉规范以 `docs/design/0.8.0/` 为准，冲突看 `07-decisions.md`；参考 PNG 是设计稿。实现后必须看真实窗口截图验收，不凭样式表字符串宣布界面完成。QSS 的已知坑见 [references/qss-pitfalls.md](references/qss-pitfalls.md)，改主题或按钮样式前先读。

## 核心

1. **运行时 `App`**：`App(name)` 创建应用，`app.run(window)` 进入循环。不要手写 `QApplication(sys.argv)`。
   - 主题：`App(name, theme="light"|"dark"|"auto")` 或 `Theme` 子类。类属性必须是 `Tokens` 字段名，写错在加载时抛错。不要写 QSS，也不要用 JSON/TOML/YAML 描述主题。运行中 `app.set_theme(...)`；`remember_theme=True` 记住用户选择（只存注册过的主题名）。
   - 密度：`density="auto"` 默认在窗口变小/高 DPI 时自动收紧（只收紧不放宽），`"modern"|"compact"` 固定；运行时 `app.set_density_mode(...)`。这是 App 级策略，不要引入 `Theme.density`。自定义控件若构造时缓存了间距或固定宽高，提供无参 `apply_metrics()`，框架会广播重算。
   - 焦点环：默认**不画**；`focus_ring=True` 或 `app.set_focus_ring(True)` 打开后只有键盘焦点画环。不要自己写 `:focus` 内联 QSS。
   - 图标：与主题模块同目录的 `icons/search.svg` 覆盖 `Icon("search")`，路径相对模块文件。仍可用 `register_icon`。
   - 窗壳：主窗口用 `DesktopWindow`，默认 Qt 自带标题栏；只有明确要求无边框才 `frameless=True`（那时才有自绘 `TitleBar` 和圆角）。`app.run(window, tray=True)` 接托盘：关窗口隐藏到托盘，菜单「退出」才结束进程；`float_ball=True` 另留置顶圆标（单击显隐主窗口，拖动换位，右键退出），不依赖托盘。圆标自己是窗口，先摆位置再 `show()`，不进页面布局。
   - 默认允许多开、不记位置；需要时 `single_instance=True, restore_geometry=True`（窗口几何只在这时才写 `window.json`）。
   - 配置分三处，不要混：进程/环境变量用应用自己的 pydantic-settings；程序参数用 `App.load_config`/`save_config`（`~/.psi6/<app>/config.json`，旧 JSON 迁移用 `ConfigMigrations`）；上次路径用 `remember_path`/`recalled_path`（失效自动清）。设置页用 `pydantic_settings`。
2. **任务 `TaskRunner`**：读盘、扫目录、网络必须 `app.runner.submit`。不要手写 `QThread`，也不要做整页任务模板。

```python
def run_job(params, *, on_progress, on_log, is_cancelled) -> JobOutcome: ...
```

`handle.cancel()` 只置 `cancel_requested`，不杀线程；工作函数看到 `is_cancelled()` 后 `raise InterruptedError`。`runner.shutdown()` 超时返回 `False` 表示线程还在跑，不会被强制结束。合同见 `psi6.jobs.file_index`（示范，不是要复制的行业模板）。

进度条：没有明确要求位置时用 `StatusProgress(window.statusBar())`（状态栏右侧，说明文字 `showMessage` 留左侧），`on_progress` 直接传 `progress.set_progress`，结束 `progress.finish(message)`。「开始」是页面主按钮，「取消」只在运行时启用；不要把开始、取消、进度条焊在一行。只有产品明确要求时才在页面区域放 `QProgressBar`，且不再往状态栏放一条。

3. **主题**：颜色、尺寸、时长只用 token。`base` 只选 `light`/`dark`（`auto` 见「选择风格」），`style` 只选 `modern`/`compact`。文字只用标题、正文、辅助三档。状态色用 `color_pressed`/`color_selected`/`color_primary_hover` 等，留空自动推导，不要自己混色；描边用 `color_control_border`。自绘用 `create_painter`/`rounded_rect_path`/`mix_color`，读 `token_color`/`token_int`/`token_ms`。动画只调时长 token，`reduced_motion: 1` 或时长 0 关闭。检查主题：`python -m psi6 theme <名称> --check`（`--json` 给脚本读）。自绘控件在 `changeEvent` 跟 `PaletteChange`/`StyleChange`，颜色只在绘制时取。
4. **窗壳通用件**：多页用 `AppShell` + `NavDestination`；一页内的工具栏、面包屑、左右栏用 `Workspace`，不要手排一列按钮当页眉。浅色画布是暖白 `color_bg`，面板纯白；默认色板石墨铜，不要加并列皮肤。层次用背景/边框：窗口 `color_bg`、面板 `color_surface`、浮层 `color_elevated`、输入 `color_sunken`；不靠阴影堆层次，只有 `Card(elevated=True)` 可带轻投影。

## Widget 生命周期纪律（保留模式铁律）

Qt Widgets 是保留模式：每个 widget 对应一个原生窗口，对象树变更**立即**通知窗口系统。可见 widget 一旦 `setParent(None)` 就立刻变成顶级窗口闪现——Web 的原子 DOM 提交和即时模式 GUI 没有这个中间态，照搬它们的"删了重建"写法必炸。

1. 可见 widget 销毁/摘除前**必须先 `hide()`**，再 `setParent(None)`/`deleteLater()`。
2. `takeAt()`/`removeWidget()` 之后 widget **仍然可见**，要显式 `hide()`。
3. `deleteLater()` 是排队销毁，不是立即；排队窗口内仍可能被绘制。
4. `show()`/`setVisible(True)` 前必须有父级（进布局或 `parent=`）；构造时可以 `hide()`，主窗口树搭完后再 `show()`。
5. **复用优先，重建是最后手段**：定容动态区（分页、标签、清单、横幅动作）构造时建好格位常驻布局，更新只改文本/样式/可见性。范例：`Pagination`（7 格位池）、`TagRow`（12 格位）、`CheckList`/`ChangeList`（行池）、`Banner`（2 动作格位）。追加式增长（如 `MessageList`）不适用池化。
6. 表格/树数据更新走模型信号（`dataChanged`/`beginInsertRows`/`beginResetModel`），不要"清空再填满"重建控件。
7. 页面切换用 `QStackedWidget`/`QStackedLayout`，不手动 show/hide 兄弟页。
8. 批量重建包 `setUpdatesEnabled(False)` … `True`（try/finally）。

规范检查器已内置 **PSI008**：同一作用域内 `setParent(None)` 前没有 `hide()`、或销毁本作用域内显示过的 widget 前没有 `hide()`，都会被 AST 检查报出。

## UI / 数据分离

- 业务数据放纯 Python 模型（pydantic/dataclass），不 import PySide6；控件只拿快照。表单用 `pydantic_form`（模型经 controller 与控件分离，回填 `form.restore(model)` 期间挡子控件信号）。
- 组件库内的取舍：`DataTable`/`TreeView` 的行数据存在控件上、模型是薄适配器——调用方只面向一个入口，避免双份存储。**应用层不要效仿**把业务状态存进控件。
- 同一数据要在多个控件以不同格式显示时，格式化放 view-model/presenter，不要在两个控件里各写一遍。
- 跨线程只传数据不碰控件：工作线程经 `TaskRunner` 的信号总线排队回 UI 线程（见下节）。

## 任务与日志接口

- 状态：提交后 `queued`，工作函数开始才 `running`；排队期间可 `cancel()`。`runner.started`/`finished` 在 UI 线程给出 `TaskHandle`；`handle.progress` 是最新 `(current, total, message)`，界面回调按间隔节流（默认 50ms）。
- 互斥槽：`submit(..., exclusive="batch")`，被挡下触发一次 `on_busy`、不触发 `on_finished`；`runner.is_busy("scan")` 查询。回调抛错不占槽。
- 按钮恢复用 `on_finished`（成功/失败/取消都触发；无参或收 `TaskHandle`）。`shutdown` 后不能再 `submit`。
- 失败：`on_failed` 一参是说明文字，二参原异常，三参堆栈文本。
- 深层日志：`psi6.runtime.logs.task_log`，不要逐层传 `on_log`。提交线程的 `ContextVar` 会进工作线程；任务里再开的线程用 `capture_task_context().run(fn)`。
- 表格日志 `LogPanel`（可筛选，最多 2000 条）；落盘 `LogJournal(path)` + `submit(..., journal=journal)`，结束 `journal.close()`；不要把 journal 再当 `on_log`（会写两遍）。终端日志 `LogConsole`：`logger.addHandler(console.handler())`。
- 快捷键：`ShortcutBook(window)` 同一序列只登记一次；命令面板 `palette.install(window)`；撤销 `EditHistory.push(label, apply=, revert=)` + `install(window)`，输入框聚焦时这些键留给输入框。
- 路径：`FileInput`/`FolderInput`。`path_changed` 每次按键发（即时校验），保存接 `path_edited`；多路径分号分隔。不要直接 `QFileDialog`。
- 用户短句用 `app.notifier`（`info` 只进状态栏）；必须看见的错误用 `fail`/`warn`。任务进行中 `DataTable.set_busy`。
- 结果表：排序 `DataTable.sort_by` 或点表头（保留选中与滚动位置）；双击 `record_activated` 拿记录副本；换序 `set_reorderable(True)`（有排序/筛选时无效），`set_history(history)` 后可撤销，`set_rows`/`clear` 使旧撤销步骤失效。

## 三件事

不要合成一个「停止」：

1. **关窗口**：`close` 不调 `cancel()`，任务保持 `running`。有托盘/悬浮球时只是隐藏；都没有时关最后一个窗口退出进程，才走退出收尾。
2. **点取消**：只对当前 `TaskHandle.cancel()`；`status` 等工作函数结束才变 `cancelled`。窗口、进程都还在。
3. **应用退出**：`aboutToQuit` 调 `runner.shutdown()`，按「窗口几何 → shutdown → 单实例锁 → 隐藏托盘/悬浮球」收尾。超时不 `terminate`。

## 选择风格

普通窗口、设置页、表单用 `style = "modern"`；表格多、面板多的工具用 `style = "compact"`。`base = "auto"` 跟系统：给 light/dark 各配一个 `Theme`（或 `Tokens`）变体，本类显式 `style` 和 token 覆盖压在变体上；变体的 `base` 不能再是 `auto`。不要发明第三套密度。

## 新项目

复制 `skills/psi6-desktop/template/` 到应用仓库。四个文件分工固定，业务只写在 `job.py`：

| 文件 | 职责 |
| --- | --- |
| `app.py` | 创建 `App`、主题与密度（默认 `density="auto"`）、`run`；`--check` 核对规范、主题和任务页 |
| `theme.py` | `Theme` 子类，类属性必须是 `Tokens` 字段 |
| `window.py` | 系统标题栏、`Workspace` 工具栏的开始/取消、状态栏进度、`LogPanel` |
| `job.py` | `run_job(*, on_progress, on_log, is_cancelled)`，行业逻辑只放这里 |

在模板目录执行（用已装好的解释器，不要在模板里单独 `uv sync`）：`python app.py --check`。退出码 0：规范通过、主题已加载、有「开始」「取消」、任务 `succeeded`；规范问题、失败或取消返回 2。

开发时用热重载，不必关进程。`dev` / `inspect` 不进 `psi6.api.STABLE`：

```powershell
python -m psi6 dev [目录]
python -m psi6 inspect [目录] --json
python -m psi6 inspect --live --json
python -m psi6 inspect --shot artifacts/inspect.png
```

`dev` 监视项目 `.py`。只改 `theme.py` 时窗口留下并立刻换肤；改 `window.py` / `job.py` 时重建窗口，进程、`App` 和进行中的任务留下。语法错误时旧窗口还在，错误写到状态栏和 stderr。`window.py` 的 `build(app)` 要按 `active_handles()` 恢复开始、取消和进度，不要假设任务只在本窗口里启动。

`inspect [目录] --json` 启动项目窗口，导出控件树、当前 `color_primary` 和窗口尺寸后退出。`--live` 读正在跑的 `dev` 进程（`127.0.0.1:17321`）。`--shot` 写出真实窗口 PNG。普通 `app.run()` 不会打开检查口。

## 页面控件（按需）

选控件前先查索引，不要凭记忆猜导入路径：`python -m psi6 catalog`（`--json` 给脚本，`catalog DataTable` 查单个）。

| 需求 | 用 |
| --- | --- |
| 主按钮 / 危险 / 幽灵 / 文字链 | `primary_button` / `danger_button` / `ghost_button` / `text_button` |
| 分区 / 空态 / 筛选 / 状态 | `Section` / `EmptyState` / `SearchField` + `DataTable.set_filter` / `StatusBadge` |
| 设置开关 | `Switch` / `SettingRow` / `field_switch` |
| 页内提示 | `Banner`（`actions=` 最多两个） |
| 工具行 / 页头 | `ActionBar` / `PageHeader` / `StatCard` |
| 类型芯片 / 换行 | `Tag` / `TagRow` / `FlowLayout` |
| 高级字段 | `field_advanced` → `Collapsible` |
| 拖放热区 / 分段 / 清单 | `DropZone` / `SegmentedControl` / `CheckList` |
| 带主体的对话框 | `ContentDialog`（短句仍用 `confirm` / `fail` / `inform`） |
| 图标缩略图 | `ImageWell`（底层 `FileInput`） |
| Agent 对话 | `MessageList` + `Composer` |
| 命令面板 / 分步 | `CommandPalette` / `Stepper` |
| 自定义控件 | 参数 → 子类钩子 → 自绘读 token；遵守生命周期纪律 |

表单分组写 `json_schema_extra={"group": "扫描"}`，选项可搜索写 `{"search": True}`。

## 浮动组件

| 需求 | 用 |
| --- | --- |
| 主窗口关掉后还能叫回来 | `FloatBall`（`app.run(float_ball=True)` 已接好） |
| 桌面常驻业务入口 | `DesktopFloatIcon`（顶层窗口，点击不抢前台） |
| 窗口内随时可达、随窗口移动 | `FloatingButton`（宿主的子控件） |
| 光标附近快速命令 | `RadialMenu`（`Qt.Popup` 环形菜单） |
| 按住甩向执行 | `HeldRadial(menu)` 接触发控件的三个鼠标事件 |
| 多入口随时可达 | `FloatingToolbar(host)`（贴边，收起只剩把手） |
| 行/节点对象操作 | `build_menu` / `attach_context_menu` |

- 「最小化后还在」用 `DesktopFloatIcon`，不要给 `FloatingButton` 加置顶标志。
- 悬浮件绝对定位，不塞布局器；要进页面就给固定尺寸空容器当宿主。
- 动作只维护一份：`ActionStore` 同时接悬浮件、`menu_actions()`、`commands()`。
- 「点击不抢前台」只靠 `WindowDoesNotAcceptFocus`，不要手写 `nativeEvent` 或 `ctypes` 设 `WS_EX_NOACTIVATE`（实测无效）。
- `FloatingButton` 的 `expandable=True` 点一下只开合面板、不发 `clicked()`；一个信号不装两种含义。

## 交互

- 确认框只用于需要用户决定的操作；危险操作 `danger_button`。
- 错误要有人话短句和下一步，不只写「失败」；空态 `EmptyState`；校验错误要有文字，不能只靠红框。
- 焦点顺序跟视觉顺序一致，不覆盖系统常见快捷键。
- 图标放主题模块旁 `icons/`，绘制尺寸用 `icon_size`，可点区域不小于 28。不用 emoji、不引另一套图标字体。
- 悬停和按下必须能分开；禁用改颜色和边框，不只降透明度。

## 禁止

- UI 线程做文件扫描、IO、HTTP；每任务一个 `QThread` 子类，或 `terminate()`/`processEvents()` 假异步
- 可见 widget 不 `hide()` 就 `setParent(None)`/`deleteLater()`（PSI008）；定容动态区销毁重建而不用格位池
- 页面私有大段 QSS，或复制一套浅色/深色皮肤；为换皮肤复制整份 QSS（只覆盖 token）
- 复制 `LogPanel`/`Section`/`EmptyState` 自己做一套；进度条和开始、取消焊在同一行
- loguru 诊断日志和操作日志混在一个控件
- 为改一行业务逻辑去改 `psi6.ui._path_picker` 等私有模块
- 绝对定位悬浮件塞布局器；`FloatingButton` 加置顶标志冒充桌面图标
- 在 psi6 里加 Excel/PDF/合并导出等业务模板

## 验证

在仓库里：

```powershell
uv run pytest
uv run python -m psi6.examples.minimal --check
uv run python -m psi6.examples.task_job --check
uv run python -m psi6.examples.custom_theme --check
uv run python -m psi6.examples.task_status --check
```

对照窗口：`python -m psi6 kit`（概览到动效，默认浅色石墨铜）；状态矩阵和四种主题组合在 `python -m psi6 kit --workbench`；整页参考 `python -m psi6`（文件索引）。改完页面后用 `python -m psi6 inspect [目录] --json` 核对「开始」「取消」、token 和窗口尺寸，再用 `--shot` 看真实窗口截图。

业务仓库提交前跑规范检查（AST，不运行代码）：找直接 `QApplication`、手写 `QThread`、直接 `QFileDialog`、内联 QSS、`processEvents`、私有导入，以及 **PSI008 生命周期违规**；`as` 别名按原名判断，坏路径报 PSI007。模板 `--check` 已内置：

```powershell
python -m psi6 check .
python -m psi6 check . --exclude src/vendor
```

动态 UI 改完还要：快速触发刷新/翻页确认无闪现；断言更新前后 `QApplication.topLevelWidgets()` 数量不变（参考 `tests/test_slot_reuse.py`、`tests/test_pagination.py`）。迁移见仓库根 `MIGRATION.md`。本机自动化只覆盖 Windows；macOS、Linux 和 150% 缩放没跑过，不要写成已通过。
