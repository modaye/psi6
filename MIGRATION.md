# 迁移

## 演示入口

`python -m psi6` 现在打开示例画廊，不再打开文件索引。`python -m psi6 kit`、`python -m psi6 kit --workbench`、`python -m psi6.examples.* --check` 已移除。看样例用画廊卡片；安装验收用 `python -m psi6 --check`；列出用例用 `python -m psi6 --json`。

## 从 0.7 迁到 0.8

0.8 只新增名字，不改既有 API 的职责。

| 0.7 | 0.8 |
| --- | --- |
| `FloatBall` 点一下会抢走前台焦点 | 不再抢。`show()` 里补了 `WindowDoesNotAcceptFocus`，签名、信号、右键菜单与 `resident` 语义都不变 |
| 没有跨组件共享的动作模型 | `ActionSpec` / `ActionStore`。`MenuAction` 与 `Command` 保持原样，`store.menu_actions()` / `store.commands()` 产出它们 |
| 窗口内的悬浮入口要自己写 | `FloatingButton(host, ...)`，宿主的子控件 |
| 桌面上常驻一个工具图标要自己写窗口 | `DesktopFloatIcon(...)`，顶层窗口，点击不抢前台 |
| 光标处没有环形菜单 | `RadialMenu(window, ...)`。绘制与命中共用同一份布局，容量自动算 |
| 想要「按住—甩方向—松手」的快速命令 | `HeldRadial(menu)` 接到三个鼠标事件上，延迟打开、拖回即取消 |
| 好几个入口要随时可达 | `FloatingToolbar(host, ...)`，贴边收起只剩把手 |
| `ToastHost` 固定贴右下角 | 同一宿主上有可见浮动件时抬到它们上方。属像素级行为变化 |

`psi6.api.STABLE` 名单不变。`FloatingButton`、`FloatingToolbar`、`DesktopFloatIcon`、`RadialMenu` 与 `HeldRadial` 只在 `psi6.ui`，不进根包 `psi6`。

## 从 0.6 迁到 0.7

| 0.6 | 0.7 |
| --- | --- |
| `App` 默认不画焦点环 | 仍然默认不画。有的控件上环很难看。需要对照键盘焦点时传 `focus_ring=True` |
| 根包用 `importlib.import_module(变量)` 懒加载 | 仍是第一次访问才导入。每个名字改成字面量 `from 模块 import 名字`，`from psi6 import App` 不变 |
| 默认浅色主色 `#2b5cd7`、深色主色 `#6e9ff2` | 默认改为石墨铜：浅色画布 `#f6f4f1`、主色 `#955836`，深色主色 `#e2b08a`。浅色深色都不含蓝、紫。要保留蓝色，写 `Theme` 子类覆盖主色、焦点色和信息色 |

不要为打包另写钩子，也不要把这些导入改回变量形式。没有界面的进程继续 `import psi6` 或 `from psi6.runtime.tasks import TaskRunner`，这两者都不会加载 `psi6.ui`。

## 从 0.4 迁到 0.5

0.5 只增加调用方式，不替换 0.4 的根包入口。

| 0.4 写法 | 0.5 |
| --- | --- |
| `on_failed` 只收一句说明 | 仍可用。声明第二个参数收到原异常，第三个参数收到堆栈文本 |
| 任务结束自己把按钮设回可用 | `submit(..., on_finished=...)`。同槽被挡下用 `on_busy`，不会触发 `on_finished` |
| 把 `on_log` 逐层传入 | 任务里直接 `task_log(...)`。任务内部再开的线程用 `capture_task_context().run(fn)` |
| 只有 `LogPanel` | 表格仍用 `LogPanel`。终端式日志用 `LogConsole`，`logger.addHandler(console.handler())` |
| 逐个 `set_path` 回填 | `form.restore(model)`，回填时不逐字段发信号 |
| 保存接 `path_changed` | `path_changed` 仍每次按键都发。保存改接 `path_edited`。清除按钮默认开启 |
| 路径记在自己的 `QSettings` 或 `.env` | 上次路径用 `remember_path` / `recalled_path`。程序参数仍用 `load_config`。进程参数留在应用自己的 pydantic-settings |

## 从 0.3 迁到 0.4

| 0.3 | 0.4 |
| --- | --- |
| `from psi6.templates import BatchToolWindow` | 不再提供。用 `DesktopWindow`、`pydantic_form`、`DataTable`、`LogPanel` 和 `app.runner.submit` 自己组合。参考 `python -m psi6` |
| `from psi6.ui.task_panel import TaskPanel` | 不再提供。开始、取消各自放按钮。进度用 `StatusProgress(window.statusBar())` |
| `DesktopWindow(title=...)` 自绘标题栏 | 默认是 Qt 标题栏。需要无边框时传 `frameless=True` |
| 浅色底 `#eef1f5` | 浅色底 `#ffffff` |
| 未写尺寸的主题，控件高 32、圆角 4 | 默认 `style="modern"`：控件高 36、圆角 6。`style="compact"`：控件高 30、圆角 4 |
| `density = "compact"` | 已删除。改成 `style = "compact"`。再写 `density` 会在加载时抛错 |

## 从 0.2 迁到 0.3

0.3 收窄了 `import psi6` 的入口。类还在原来的模块里，没有另做一套兼容转发。

## 框架入口

仍从根包导入：

```python
from psi6 import (
    App,
    DesktopWindow,
    JobOutcome,
    TaskHandle,
    TaskRunner,
    TaskStatus,
    Theme,
    TitleBar,
    Tokens,
    TrayIcon,
    contrast_notes,
)
```

`Theme` 和 `contrast_notes` 也可以继续从 `psi6.theme` 导入，是同一个对象。

## 移出根包

| 0.2 | 0.3 |
| --- | --- |
| `from psi6 import DataTable` 以及其他控件 | `from psi6.ui.data_table import DataTable`，其余控件仍在 `psi6.ui` 的对应模块 |
| `from psi6 import BatchToolWindow` | 0.4 起不再提供，见上一节 |
| `from psi6 import run_file_index` | `from psi6.jobs.file_index import run_file_index` |
| `from psi6 import ConfigStore, Notifier` | `from psi6.runtime import ConfigStore, Notifier` |

## 行为

- `TaskHandle.cancel()` 之后先看 `cancel_requested`。`status` 要等工作函数结束才变成 `cancelled`。
- `runner.shutdown()` 超时返回 `False` 时，线程还在跑，不会被杀掉。
- `App` 在非主线程构造或 `run` 会抛出 `RuntimeError`。不要在事件循环里再调用 `run`。
- `LogPanel` 默认只留最近 2000 条。需要更长历史时传入 `max_entries`。

未发布版本里主题的改法：

| 0.5 写法 | 之后 |
| --- | --- |
| `console.append_record(record)` | 用 `console.append(record)`。`append` 同时接受 `LogRecord` 和纯文本 |
| `base` 只能 `light` / `dark` | 增加 `auto`。跟随系统时给 `light` / `dark` 两个变体，本类显式写的 `style` 和覆盖压在变体上 |
| 主题切换自己重画 | `LogConsole` 按存下来的记录整片重画，`Sparkline` 重绘。字体族和字号也会进 `QApplication.setFont` |
| 主题选择只活在本次进程 | `App(..., remember_theme=True)` 把选择写进 `theme.json`；默认仍不记 |
| 按下态沿用画布色，和悬停拉不开 | `color_pressed` 自动推导或显式覆盖。普通、幽灵、导航、图标、标题按钮和拖放区都已接入 |
| 对比度只看正文与背景 | `contrast_notes` 覆盖按钮、辅助文字、侧栏和气泡，并支持半透明色。旧调用方式不变 |
| 主题检查靠肉眼看预览 | `python -m psi6 theme <名称> --check`；`--json` 给脚本读。自定义主题用 `模块:类名` |

## 示例

安装后运行：

```powershell
python -m psi6 --check
```

新项目可从 `skills/psi6-desktop/template/` 复制 `app.py` 和 `theme.py`。该目录不是运行时依赖。
