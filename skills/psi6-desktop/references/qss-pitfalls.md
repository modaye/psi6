# QSS 坑（只在 `psi6.theme.apply` 这一处写 QSS）

来自真实排障的结论，改主题或按钮样式前先读这里。

- **大样式表丢弃窗口 ≈ 7 条顶层规则**：在 `build_stylesheet` 这种全局大表里，`QPushButton#psi6X` 这类 ID 规则只要落在通用 `QPushButton` 规则之后**超过约 7 条顶层规则**，就会被 Qt 的 QSS 引擎**静默丢弃**（不报错）。通用 `:hover/:pressed/:disabled/:focus` 四条已占 4 个槽位，再多塞 ID 组就装不下。插入空 `QPushButton {}` 或带声明的完整 `QPushButton {...}` 都**无法重置**这个窗口。
- **后果**：想靠"把 8 组主题按钮规则集中到通用 `QPushButton` 旁边"来修样式是行不通的，它们永远退化为普通次级按钮外观。
- **正解**：主题按钮必须用**按控件 `setStyleSheet`**（`psi6.ui` 控件构造时调 `apply_psi6_button_stylesheet` 里的 `apply_psi6_button_style`），独立解析、不受全局层叠丢弃影响；主题切换由 `PaletteChange` 事件过滤器重新套用。`apply.py` 已封装好这些，新主题按钮照抄即可。
- **顶层 `#` 行注释会吞掉其后所有规则**：QSS 只认 `/* */`。f-string 里写 `# 说明` 会被当成坏 ID 选择器，导致该行之后全部规则失效（连前面的规则都退化）。注释一律用 `/* ... */`，或移到 f-string 之外。
- **纯 `QWidget` 子类要 `WA_StyledBackground`**：不设该属性时 QSS 的 `background`/`border` 不绘制（横幅底色会一直是空的）。凡是挂了带背景/边框全局规则的 `QWidget` 子类（`Banner`/`EmptyState`/`ActionBar`/…），`__init__` 里都加 `self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)`。
- **原生焦点框（PE_FrameFocusRect）与 QSS 焦点环叠加 = 双框**：`QPushButton`（以及 `QLineEdit`/`QTabBar::tab`/`QToolButton` 等）获得键盘焦点时，Fusion 会通过 QSS 的 `outline` 属性画一圈 1px 浅灰框（`PE_FrameFocusRect`）。这圈原生灰框会叠在 psi6 自己用 `border` 画的彩色焦点环**内侧**，看起来像"浅色内部线条/方框"。**正解**：在每个 `:focus` 规则里加 `outline: none;`（见 `apply.py` 全部 `:focus` 规则都已加）。注意这和"不要用 outline 画焦点环"（outline 在内容矩形内画框、压住文字）是两回事——`outline: none` 是**关掉**原生框，用法正确且必需。
- **`setStyleSheet` 会重置底层 style，`QProxyStyle` 套不进去**：想用 `QProxyStyle` 包一层 `Fusion`（比如 `drawPrimitive(PE_FrameFocusRect)` 直接 return 来消原生焦点框）在 psi6 里基本无效——`QApplication.setStyleSheet(...)` 内部会用**默认** style 重建 `QStyleSheetStyle`，把之前 `setStyle` 装的代理风格丢掉，且设置过 stylesheet 后再次 `setStyle` 也会被忽略。所以消原生焦点框只能靠 QSS 的 `outline: none`，不要指望 `QProxyStyle`。
- **offscreen 渲染看不到原生焦点框**：`QT_QPA_PLATFORM=offscreen` 下 Qt 不画 `PE_FrameFocusRect`，所以离屏 `grab()`/`render()`（以及视觉检查出图）永远干净——但真实平台上用户照样能看到那圈灰框。验证"原生焦点框是否消除"必须在**真实显示平台**抓图，离屏只能验证 QSS 彩色环本身。
