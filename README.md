# psi6

缁欑紪鐮?Agent 鐢ㄧ殑 PySide6 妗岄潰妗嗘灦锛氳繍琛屾椂銆佸悗鍙颁换鍔°€丳ython 涓婚涓庣獥鍙ｅ澹炽€傛柊绐楀彛鐢?`Workspace` 鏀惧伐鍏锋爮銆侀潰鍖呭睉鍜屽乏鍙虫爮锛堟爮鍙樉闅愶紝甯冨眬鍙寔涔呭寲锛夛紱澶氫唤鏂囨。鐢?`TabView` 鐨勬爣绛鹃〉锛涚粨鏋滅敤 `DataTable` 鎺掑簭绛涢€夛紱鍙傛暟鐢?`pydantic_form`锛屾牎楠岄敊璇暀鍦ㄥ瓧娈典笅锛涗晶鏍忔崲椤电敤 `AppShell`銆?

> **鐘舵€?*锛?.8.0銆傛牴鍖呭叕寮€鍏ュ彛锛坄psi6.api.STABLE`锛夊湪 0.x 鍐呰亴璐ｄ笉鍙橈紱鎺т欢灞傦紙`psi6.ui`锛夊彲鐢ㄤ絾涓嶉€愪釜鎵胯绋冲畾绾у埆銆傞粯璁よ壊鏉垮凡瀹氫负鐭冲ⅷ閾滐紝瀛楁鍚嶇ǔ瀹氾紝鍙€夌毊鑲や粛鐢ㄥ悓涓€缁勫瓧娈点€?.8.0 鏂板娴姩浜や簰锛坄FloatingButton` / `DesktopFloatIcon` / `RadialMenu`锛変笌鍏变韩鍔ㄤ綔灞傦紙`ActionSpec` / `ActionStore`锛夈€傝瑙併€岀ǔ瀹氳竟鐣屻€嶃€?

## 瑕佹眰涓庢敮鎸佸钩鍙?

- **Python**锛氣墺 3.13銆侰I 鍦?3.13 涓婅窇 Windows銆乁buntu銆乵acOS锛屽苟鍦?Ubuntu 涓婂彟璺?3.14銆傚皻鏈湪 3.14 涓婂仛杩囨闈㈣瑙夐獙鏀躲€?
- **渚濊禆**锛歚pyside6>=6.8`銆乣pydantic>=2.11`锛圦t 鏄緝澶х殑浜岃繘鍒朵緷璧栵紝棣栨瀹夎浼氭媺鍙栧搴斿钩鍙扮殑 wheel锛?
- **宸查獙璇?*锛歐indows 鏈満锛屽父瑙?DPI
- **寰呰ˉ楠岃瘉**锛歮acOS銆丩inux锛屼互鍙婇珮 DPI锛?50%+锛夌缉鏀锯€斺€斾氦浜掍笌瑙嗚灏氭湭鍦ㄨ繖浜涚幆澧冨畬鏁磋窇杩囥€侰I 宸插湪涓夊钩鍙版墽琛?wheel 鍐掔儫娴嬭瘯锛屼絾鍔熻兘/瑙嗚楠岃瘉寰呰ˉ銆?

## 瀹夎

```powershell
pip install psi6
python -m psi6 gallery
```

## 5 鍒嗛挓蹇€熷紑濮?

```python
from psi6 import App, DesktopWindow
from psi6.ui.buttons import primary_button, ghost_button
from psi6.ui.workspace import Workspace
from psi6.ui.data_table import DataTable

app = App("demo")
window = DesktopWindow(title="婕旂ず")
work = Workspace()
work.set_crumbs(["鏂囦欢", "绱㈠紩"])
work.toolbar.add_primary(primary_button("寮€濮?))
work.toolbar.add_secondary(ghost_button("鍙栨秷"))
table = DataTable(("name", "value"))
table.set_rows([{"name": "璁板綍", "value": 1}])
work.set_pane("center", table)
window.set_body(work)
raise SystemExit(app.run(window))
```

寮€濮嬪拰鍙栨秷鏄垎寮€鐨勬寜閽€傝繘搴︽病鏈夋寚瀹氫綅缃椂锛岀敤 `StatusProgress(window.statusBar())`銆備笉瑕佹妸寮€濮嬨€佸彇娑堝拰杩涘害鎺掓垚涓€琛屻€?

浠?`python -m psi6 gallery` 鎵撳紑缁熶竴绀轰緥鍏ュ彛锛氭寜鍏ラ棬銆佷换鍔°€佺粍浠跺拰鍦烘櫙娴忚锛屽苟鐩存帴鍚姩鍙繍琛岀ず渚嬨€俙python -m psi6 kit` 淇濈暀涓虹粍浠朵笌涓婚宸ヤ綔鍙帮紱`python -m psi6` 浠嶆墦寮€鏂囦欢绱㈠紩绀轰緥锛岀敤鏉ョ湅浠诲姟鐢熷懡鍛ㄦ湡缁勫悎锛屼笉鏄澶嶅埗鐨勮涓氭ā鏉裤€?

Agent 鎺ㄨ崘璺緞锛氬厛杩愯 `python -m psi6 catalog --json` 鏌ュ叕寮€鎺т欢涓庡鍏ヨ矾寰勶紝鍐嶇敤 gallery 涓殑渚嬪瓙纭缁勫悎鏂瑰紡锛涘啓瀹屽悗杩愯 `python -m psi6 check <鐩綍>` 妫€鏌ョ洿鎺ュ垱寤?`QApplication`銆佹墜鍐?`QThread`銆佽皟鐢?`QFileDialog`銆佸唴鑱?QSS 绛夋鏋剁害鏉熴€俙python -m psi6 theme --check` 妫€鏌ュ唴缃富棰樺姣斿害锛宍--json` 杈撳嚭 token 鍜岃瘖鏂€?

娴呰壊鍜屾繁鑹叉槸鍚屼竴濂楃煶澧ㄩ摐銆傜敾甯冩殩鐧芥垨鏆栫偔锛屼富鑹叉槸閾滐紝鎴愬姛鏄豢銆俙style` 鍙€?`modern` 鎴?`compact`銆?

## 澶栬

`python -m psi6 gallery` 鎵撳紑缁熶竴绀轰緥鐩綍锛沗python -m psi6 kit` 鎵撳紑缁勪欢涓庝富棰樺伐浣滃彴銆傛祬鑹茬敾甯冩槸鏆栫櫧锛岄摐鍙敤鍦ㄤ富鎿嶄綔銆佺劍鐐瑰拰閫変腑涓娿€傛繁鑹叉槸鍚屼竴濂楄鑹层€?

![娴呰壊姒傝](docs/images/showroom-light.png)

![娣辫壊姒傝](docs/images/showroom-dark.png)

鎸夐挳銆佽緭鍏ャ€佸弽棣堝拰鎶藉眽锛?

![鎸夐挳](docs/images/buttons.png)

![杈撳叆](docs/images/inputs.png)

![鍙嶉](docs/images/feedback.png)

![鎶藉眽](docs/images/drawer.png)

## 绋冲畾杈圭晫锛?.7.0锛?

| 灞?| 鍏煎 |
| --- | --- |
| `psi6.api.STABLE` | 0.x 鍐呰亴璐ｄ笉鍙樸€傛柊澧炲弬鏁板甫榛樿鍊笺€傚悕鍗曞彉灏戞椂蹇呴』鍏堝啓 `MIGRATION.md` |
| `psi6.ui` | 鍏紑鍙敤锛屼笉閫愪釜鎵胯绋冲畾 |
| `psi6.runtime` | 浠ユ枃妗ｉ噷鐨勫叕寮€鍏ュ彛涓哄噯銆傚唴閮ㄦā鍧椾笉淇濊瘉鍏煎 |
| `_` 寮€澶寸殑妯″潡 | 鍐呴儴瀹炵幇锛屼笉瑕佷緷璧?|

- 鏍瑰寘鍙鍑?`psi6.api.STABLE` 鍚嶅崟锛歚App`銆乣TaskRunner`銆乣TaskHandle`銆乣TaskStatus`銆乣JobOutcome`銆乣Theme`銆乣Tokens`銆乣contrast_notes`銆乣DesktopWindow`銆乣TitleBar`銆乣TrayIcon`銆傚叾瀹冩帶浠朵粠 `psi6.ui` 瀵煎叆銆?
- 涓婚 `Tokens` 鐨勫瓧娈靛悕涓?`Theme` 瀛愮被鎺ュ彛鏄ǔ瀹氬绾︺€傞粯璁よ壊鏉垮畾涓虹煶澧ㄩ摐锛涘彲閫夌毊鑲や粛鐢ㄥ悓涓€缁勫瓧娈佃鐩栦富鑹层€?
- 鐮村潖鎬у彉鏇村啓鍏?`MIGRATION.md` 骞跺崌涓€涓鐗堟湰銆?

## 涓€椤电獥鍙?

榛樿鐢?Qt 鏍囬鏍忋€傚彧鏈夋槑纭姹傛棤杈规鏃舵墠浼?`frameless=True`銆?

```python
from psi6 import App, DesktopWindow
from psi6.ui.buttons import ghost_button, primary_button
from psi6.ui.data_table import DataTable
from psi6.ui.workspace import Workspace

app = App("demo")
window = DesktopWindow(title="婕旂ず")
work = Workspace()
work.set_crumbs(["鏂囦欢", "绱㈠紩"])
work.toolbar.add_primary(primary_button("寮€濮?))
work.toolbar.add_secondary(ghost_button("鍙栨秷"))
table = DataTable(("name", "value"))
table.set_rows([{"name": "璁板綍", "value": 1}])
work.set_pane("center", table)
window.set_body(work)
raise SystemExit(app.run(window))
```

寮€濮嬪拰鍙栨秷鏄垎寮€鐨勬寜閽€傝繘搴︽病鏈夋寚瀹氫綅缃椂锛岀敤 `StatusProgress(window.statusBar())`銆備笉瑕佹妸寮€濮嬨€佸彇娑堝拰杩涘害鎺掓垚涓€琛屻€?

鍙傛暟琛ㄧ敱妯″瀷鐢熸垚銆俙group` 鍑哄垎缁勬爣棰橈紝`search` 璁╅€夐」鍙互杈撳叆绛涢€夈€傛帶浠惰兘鎺ュ彈鐨勫€间粛浠ユā鍨嬫牎楠屼负鍑嗭紝閿欒鏂囧瓧鐣欏湪璇ュ瓧娈典笅銆?

```python
from pydantic import BaseModel, Field
from psi6.ui.form import pydantic_form

class Scan(BaseModel):
    count: int = Field(
        default=1,
        gt=0,
        le=10,
        description="鏁伴噺",
        json_schema_extra={"group": "鎵弿"},
    )

form = pydantic_form(Scan)
```

## 鍚庡彴浠诲姟

鐣岄潰鍙睍绀猴紝鎵ц鍦?`TaskRunner`銆俙cancel()` 鍙彂鍑鸿姹傦紝缁撴潫鐪?`TaskHandle.status`銆傚叧鎺夌獥鍙ｄ笉浼氬彇娑堜换鍔★紝搴旂敤閫€鍑烘椂鎵嶆敹灏俱€?

```python
def run_job(*, on_progress, is_cancelled) -> str:
    on_progress(1, 1, "瀹屾垚")
    if is_cancelled():
        raise InterruptedError
    return "ok"

handle = app.runner.submit(
    run_job,
    on_succeeded=lambda value: None,
    on_failed=lambda message: None,
)
handle.cancel()
```

鍚屼竴妲借繕鍦ㄨ窇鏃讹紝鐢?`exclusive="batch"`銆傝鎸′笅璧?`on_busy`锛屾寜閽仮澶嶈蛋 `on_finished`銆俙on_failed` 鍙互鍙帴璇存槑鏂囧瓧锛屼篃鍙互鍐嶆帴鍘熷紓甯稿拰鍫嗘爤锛堢涓夊弬鏁帮級銆傚伐浣滃嚱鏁颁换鎰忔繁搴﹀啓鏃ュ織鐢?`psi6.runtime.logs.task_log`銆傛彁浜ょ嚎绋嬩笂鐨?`ContextVar` 浼氳繘杩欐浠诲姟锛涗换鍔￠噷鍐嶅紑鐨勭嚎绋嬬敤 `psi6.runtime.logs.capture_task_context().run(fn)`銆?

鏃ュ織鏈変袱绉嶃€傝绛涢€夌敤 `LogPanel`銆傝鎺ュ埌鏍囧噯搴?logging锛?

```python
import logging
from psi6.ui.log_console import LogConsole

console = LogConsole()
logging.getLogger("myapp").addHandler(console.handler())
```

`LogConsole` 鎶婅褰曠暀鍦ㄦ帶浠堕噷锛屽垏鎹富棰樻椂鏁寸墖鎸夋柊閰嶈壊閲嶇敾銆?

## 涓婚

涓婚鏄?`Theme` 鐨勫瓙绫汇€俙base` 閫?`light`銆乣dark` 鎴?`auto`锛宍style` 閫?`modern` 鎴?`compact`銆傚叾浣欑被灞炴€у繀椤绘槸 `Tokens` 鐨勫瓧娈碉紝鍐欓敊浼氬湪鍔犺浇鏃舵姏閿欍€傚姣斿害涓嶈冻鍙繑鍥炶鏄庯紝涓嶉樆姝㈠姞杞姐€?

```python
from psi6 import Theme, contrast_notes

class Desk(Theme):
    name = "desk"
    base = "light"
    style = "compact"

app = App("demo", theme=Desk)
contrast_notes(app.tokens)
```

`base = "auto"` 璺熼殢绯荤粺娴呰壊/娣辫壊銆傜粰鍑?`light` / `dark` 涓や釜鍙樹綋鏃堕厤鑹插彇褰撳墠鏂规閭ｄ竴浠斤紝鏈被鏄惧紡鍐欑殑 `style` 鍜?token 瑕嗙洊鍘嬪湪瀹冧笂闈細

```python
class Desk(Theme):
    name = "desk"
    base = "auto"
    light = DeskLight   # Theme 瀛愮被銆佸疄渚嬫垨 Tokens
    dark = DeskDark
    style = "compact"
```

`App` 鏀跺埌绯荤粺鏂规鍙樺寲鏃讹紝`"auto"` 鍜岃繖绫讳富棰樺璞￠兘浼氶噸濂楋紱`base` 鍥哄畾涓?`light` / `dark` 鐨勪富棰樹笉鍙楀奖鍝嶃€?

鐘舵€佽壊涓嶅繀閫愪釜鍐欍€俙color_pressed`銆乣color_selected`銆乣color_primary_hover`銆乣color_primary_pressed`銆乣color_danger_hover`銆乣color_danger_pressed` 鐣欑┖鏃剁敱鍩虹鑹叉帹瀵硷細鎸変笅姣旀偓鍋滃姣旀洿寮猴紝閫変腑鏄富鑹茬殑娴呭簳銆傚彧鏀?`color_primary` 涔熶細寰楀埌閰嶅鐨勬偓鍋滃拰鎸変笅鑹诧紱闇€瑕佺壒娈婃晥鏋滄椂鍐嶅啓鍊艰鐩栥€傚窘鏍囩敤鐨?`color_*_tint` / `color_*_ink` 鍚屾牱鐢辨垚鍔熴€佽鍛娿€佷俊鎭€佸嵄闄╄壊鎺ㄥ锛氭祬搴曟贩鍏ヨ〃闈㈣壊锛屽瓧鑹叉贩鍏ユ鏂囪壊銆?

涓庝富棰樻ā鍧楀悓鐩綍鐨?`icons/search.svg` 浼氳鐩栧悓鍚嶅浘鏍囥€俙psi6.theme.builtin_themes()` 鍒楀嚭闅忓寘鎻愪緵鐨勪富棰樸€俙python -m psi6 theme` 鍒楀嚭涓婚锛宍python -m psi6 theme obsidian --check` 妫€鏌ュ姣斿害锛堥€€鍑虹爜 0 鏃犻棶棰樸€? 鏈夎瘖鏂€? 鏃犳硶鍔犺浇锛夛紝鍔?`--json` 杈撳嚭鍏ㄩ儴 token 涓庤瘖鏂€傝嚜瀹氫箟涓婚鐢?`妯″潡:绫诲悕`銆?

## 榛樿琛屼负

榛樿鍙互澶氬紑锛屼篃涓嶅啓绐楀彛浣嶇疆銆傞渶瑕佹椂鍐嶆墦寮€锛?

```python
app.run(window, tray=True, single_instance=True, restore_geometry=True)
```

閰嶇疆鍒嗗洓澶勶細杩涚▼鍜岀幆澧冨彉閲忕敤搴旂敤鑷繁鐨?pydantic-settings锛涚▼搴忓弬鏁扮敤 `load_config` / `save_config`锛涗笂娆¤矾寰勭敤 `remember_path` / `recalled_path`锛涗富棰橀€夋嫨鍙湁 `App(..., remember_theme=True)` 鎵嶅啓 `theme.json`銆傝〃鍗曞洖濉敤 `form.restore(model)`锛屾湡闂翠笉閫愬瓧娈靛彂淇″彿銆傝矾寰勪繚瀛樻帴 `path_edited`锛屽嵆鏃舵牎楠屾墠鐢?`path_changed`銆傚涓矾寰勭敤鍒嗗彿鍒嗛殧銆?

閰嶇疆鏂囦欢鎹熷潖鏃剁敤妯″瀷榛樿鍊笺€傜獥鍙ｅ嚑浣曟崯鍧忔椂淇濇寔璋冪敤鏂圭粰鐨勫昂瀵搞€傜郴缁熸病鏈夋墭鐩樻椂锛宍tray=True` 涓嶉樆姝㈠叧闂獥鍙ｅ拰閫€鍑鸿繘绋嬨€俙float_ball=True` 浼氬湪灞忓箷涓婄暀涓€涓彲鎷栧姩鐨勫渾鏍囷紝鍏抽棴涓荤獥鍙ｆ敼涓洪殣钘忥紝鍗曞嚮鍦嗘爣鍐嶆墦寮€銆?

## 涓婚閫夋嫨

杩愯涓垏鎹㈢敤 `set_theme`锛宍theme_name` 璇诲綋鍓嶆爣璇嗐€傚瓧绗︿覆鏃㈠彲浠ユ槸鏂规锛屼篃鍙互鏄敞鍐岃繃鐨勪富棰樺悕銆?

```python
app.set_theme("auto")        # light / dark / auto
app.set_theme("obsidian")    # 鍐呯疆涓婚鍚?
app.set_theme(MyBrand)       # Theme 绫讳細鑷姩鐧昏鍚嶅瓧

App("demo", theme="light", theme_choices=[MyBrand, Mono])
```

`remember_theme=True` 鏃?`set_theme` 鎶婂悕瀛楀啓杩?`theme.json`锛屼笅娆″惎鍔ㄨ鐩?`theme` 鍙傛暟銆傚彲鎭㈠鐨勫彧鏈夋敞鍐岃繃鐨勪富棰橈紙鍐呯疆涓婚銆乣theme_choices`銆乣theme` 涓?`set_theme` 鐢ㄨ繃鐨?`Theme`锛夛紱`Tokens` 娌℃湁鍚嶅瓧锛屼笉鍐欓厤缃€俙theme.json` 琚敼鎴愯涓嶅嚭鐨勫悕瀛楁椂璁颁竴琛?warning锛岀敤榛樿涓婚銆?

## 鍝嶅簲寮忓瘑搴?

閰嶈壊鍜屽昂瀵稿垎寮€锛歚Theme.base` / `Theme.style` 鏄潤鎬佷富棰橈紝`density` 鏄?**`App` 绾х殑杩愯鏃剁瓥鐣?*鈥斺€斾笉鏂板 `Theme.density`锛屼篃涓嶅線 `Tokens` 閲屽姞瀛楁銆?

```python
App("demo", theme="light", density="auto",
    compact_max_width=760, compact_max_height=540)

app.density_mode                  # "auto" / "modern" / "compact"
app.set_density_mode("compact")   # 鎵嬪姩鍥哄畾锛涗紶 "auto" 浜ゅ洖绐楀彛鍒ゅ畾
app.density_changed.connect(on_density_changed)
```

`density_changed` 鐨勫弬鏁版槸**褰撳墠鐢熸晥鐨勫昂瀵搁鏍?*锛歚compact`銆乣modern`锛屾垨 `theme`锛坄auto` 涓旂┖闂村厖瓒筹紝娌跨敤涓婚鑷甫灏哄锛夈€傛墜鍔ㄥ垏鎹㈠拰绐楀彛 Resize 瑙﹀彂鐨勮嚜鍔ㄧ炕杞兘浼氬彂锛涙崲涓婚銆佽窡闅忕郴缁熸祬娣辫壊涓嶅彂銆?

- `auto`锛堥粯璁わ級锛氫富绐楀彛閫昏緫瀹?< `compact_max_width` 鎴栭珮 < `compact_max_height` 鏃讹紝鎶?`compact` 灏哄棰勮鍘嬪埌褰撳墠涓婚涓婏紱`devicePixelRatio() >= 2` 鏃堕槇鍊间箻 1.25 鏇村鏄撴敹绱с€俁esize 鍘绘姈 120ms锛屽彧鍦ㄧ敓鏁堝瘑搴︾湡姝ｇ炕杞椂閲嶅涓婚銆?
- **鍙敹绱с€佷笉鏀惧**锛氱┖闂村厖瓒虫椂娌跨敤涓婚鑷甫灏哄锛屾樉寮忛€変簡绱у噾涓婚鎴栧啓浜嗚嚜瀹氫箟搴﹂噺鐨勪富棰樹笉浼氳鎮勬倓鏀规帀锛涘彧鏈夋墜鍔?`modern` 浼氫富鍔ㄦ斁瀹姐€傚瘑搴﹀湪涓婚瑙ｆ瀽鏈熬鍙犲姞锛屾墍浠?`set_theme` 涓庣郴缁熸祬娣辫壊璺熼殢涔嬪悗浠嶇劧鐢熸晥銆?
- `apply_theme` 闄や簡閲嶈 QSS锛岃繕浼氬箍鎾?`apply_metrics()`锛氶亶鍘嗘墍鏈夋帶浠跺強鏁存５甯冨眬鏍戯紝璁╂瀯閫犳椂缂撳瓨浜嗛棿璺?/ 鍥哄畾瀹介珮鐨勬帶浠跺拰鑷畾涔?`QLayout`锛堟敹涓嶅埌 `StyleChange`锛夎窡鐫€閲嶆帓銆傝嚜瀹氫箟鎺т欢鍙鎻愪緵**鍙棤鍙傝皟鐢?*鐨?`apply_metrics()` 灏变細琚嚜鍔ㄥ埛鏂帮紱绛惧悕涓嶅悎绾﹀畾鎴栧崟涓?hook 鎶涢敊鍙烦杩囧畠锛屼笉褰卞搷鍏跺畠鎺т欢銆?
- `psi6.theme.style_metrics("compact")` 杩斿洖鏌愰鏍煎叏閮ㄥ昂瀵搁璁剧殑鍓湰锛沗psi6.theme.runtime.metrics_scale()` 缁欏嚭褰撳墠鎺т欢楂樺害鐩稿 `modern` 鐨勬瘮渚嬶紙閽冲湪 0.5 ~ 2.0锛夛紝鐢ㄦ潵缂╂斁娌℃湁瀵瑰簲 token 鐨勭‖缂栫爜鐣欑櫧銆?
- 缁勪欢鐩綍銆屼富棰樸€嶉〉鏈?鑷姩 / 瀹芥澗 / 绱у噾 涓変釜鎵嬪姩鎸夐挳锛岀姸鎬侀殢 `density_changed` 鏇存柊銆?

## 閿洏鐒︾偣鐜?

鐒︾偣鐜粯璁?*鍏抽棴**銆傛墦寮€涔嬪悗鍙窡閿洏鐒︾偣锛歍ab銆丼hift+Tab銆佸揩鎹烽敭鍜岀▼搴忚皟鐢ㄧ殑 `setFocus()` 浼氱敾鍑虹幆锛岄紶鏍囩偣鍑讳笉浼氥€備富鎸夐挳鍜屽嵄闄╂寜閽鐣欎竴鍦堥€忔槑杈癸紝骞舵妸 2px 鐖剁骇琛ㄩ潰鐣欏湪澶栬竟璺濋噷锛岃仛鐒﹀彧鏀硅竟鐨勯鑹诧紝鎺т欢澶栨灏哄涓嶅彉銆傜姸鎬侀瑙堢敤 `psi6State="focus"`锛屼笉渚濊禆閿洏銆?

```python
App("demo", theme="light", focus_ring=True)

app.focus_ring               # False / True
app.set_focus_ring(True)     # 杩愯鏃跺紑鍏筹紝绔嬪嵆閲嶅涓婚
```

寮€鍏冲悓鏃朵綔鐢ㄤ簬鍏ㄥ眬 QSS 鍜屾寜鎺т欢鏍峰紡鍖栫殑涓婚鎸夐挳銆俙set_theme`銆佺郴缁熸祬娣辫壊璺熼殢銆佸搷搴斿紡瀵嗗害鍒囨崲閮戒笉浼氶噸缃畠銆俙build_stylesheet` 涓?`psi6_button_stylesheet` 榛樿涔熺敓鎴愮劍鐐圭幆銆?

Qt 鏍峰紡琛ㄦ病鏈?`outline`锛屼篃鐢讳笉鍑哄～鍏呭拰鐜箣闂寸殑缂濄€傜埗绾ц〃闈㈢紳鍥犳鍦ㄧ幆鐨勫渚с€傞敊璇瓧娈佃仛鐒︽椂淇濈暀绾㈣壊鎺т欢杈癸紝閿欒鍙ュ瓙浠嶅湪瀛楁涓嬨€?

鏍蜂緥 `python -m psi6 kit` 浣跨敤榛樿娴呰壊锛屼篃灏辨槸鐭冲ⅷ閾溿€傚甫鐘舵€佺煩闃电殑缁勪欢鐩綍鏄?`python -m psi6 kit --workbench`锛屼富棰橀〉鍙互鐜板満鍏抽棴鎴栨墦寮€鐒︾偣鐜€?

## 澶氳鍥炬枃妗ｄ笌闈㈡澘甯冨眬

`TabView` 绠′竴椤甸噷鐨勫浠芥枃妗ｏ紝`Workspace` 绠¤繖涓€椤电殑鍒嗘爮锛涗袱鑰呯殑甯冨眬閮借兘鎸佷箙鍖栧埌搴旂敤鏁版嵁鐩綍銆?

```python
from PySide6.QtWidgets import QLabel
from psi6.runtime.config import ConfigStore
from psi6.ui.tab_view import TabView
from psi6.ui.workspace import Workspace

store = ConfigStore()  # 娴嬭瘯鍙紶涓存椂鐩綍锛欳onfigStore(tmp_path)
work = Workspace()
tabs = TabView()                     # 鍙叧闂€佸彲鎷栧姩閲嶆帓锛屽叏鍏虫帀鏄剧ず绌烘€?
tabs.add_tab("readme", "璇存槑", QLabel("璇存槑"))
tabs.add_tab("diff", "鍙樻洿", QLabel("鍙樻洿"))
work.set_pane("left", QLabel("瀵艰埅"))
work.set_pane("center", tabs)
work.set_pane("right", QLabel("灞炴€?))
work.set_pane_visible("right", False)  # 闅愯棌鍙槸鎽樹笅鏉ワ紝鎺т欢淇濈暀

# 閫€鍑哄墠
tabs.save_state(store, "demo")
work.save_state(store, "demo")

# 涓嬫鍚姩锛氬厛鐢?add_tab 鎶婃帶浠舵斁鍥炴潵锛屽啀鎭㈠椤哄簭涓庡綋鍓嶉」
tabs.restore_state(store, "demo")
work.restore_state(store, "demo")
```

- `TabView.state()` 榛樿鍙 `keys` 椤哄簭鍜?`current`锛?*涓嶈鎺т欢**銆傜敤杩囧浘鏍囥€佽矾寰勩€佷慨鏀规垨鍥哄畾鏃讹紝鎵嶄細澶氫竴涓?`items`銆傜姸鎬侀噷鍑虹幇浣嗘病鏈夊搴旀帶浠剁殑 key 浼氳蹇界暐锛屽綋鍓嶅鍑烘潵鐨勬爣绛捐拷鍔犲埌鏈熬锛屾枃浠堕噷灏戝啓鍑犱釜 key 涔熶涪涓嶆帀宸叉墦寮€鐨勬枃妗ｃ€俙close_tab` 鎶婃帶浠朵氦杩樿皟鐢ㄦ柟锛坄setParent(None)`锛屼笉閿€姣侊級锛岄渶瑕佸鐢ㄥ氨鑷繁鐣欏紩鐢ㄣ€?
- `Workspace.state()` 璁?`hidden` / `sizes` / `dragged`銆傚搴︽寜 **鏍忓悕** 鑰屼笉鏄笅鏍囦繚瀛橈紝闅愯棌涓€鏍忓悗鍐嶆仮澶嶄笉浼氳鍏朵綑鏍忕殑瀹藉害涓蹭綅锛涙嫋鍔ㄩ噴鏀惧悗鍙?`layout_changed`锛宍set_pane_visible` 鏀瑰彉鏄鹃殣鏃朵篃鍙戙€?
- 涓よ€呴兘鍙仛鍒嗘爮涓庢爣绛撅紝**涓嶆彁渚?`QDockWidget` 娴姩绐楀彛鎴栬嚜鐢卞仠闈?*锛涙枃浠朵笉瀛樺湪銆佹崯鍧忔垨瀛楁绫诲瀷涓嶅鏃跺畨鍏ㄨ烦杩囷紝甯冨眬淇濇寔鍘熸牱銆?
- 甯冨眬鍐欒繘 `tabs.json` / `layout.json`锛屼笌绐楀彛鍑犱綍鐨?`window.json` 鍒嗗紑锛涙枃浠跺悕鍙敤鏋勯€犲弬鏁?`state_file` 瑕嗙洊銆?

## 鍙抽敭涓婁笅鏂囪彍鍗?

`DataTable` / `TreeView` / `TabView` 閮芥敮鎸佸彸閿彍鍗曘€傜敤 `MenuAction` 鎻忚堪椤癸紝鑿滃崟鍥炶皟鑳芥嬁鍒板彸閿懡涓殑琛屻€佽妭鐐规垨椤电锛?

```python
from psi6.ui import MenuAction, MenuTarget

def row_menu(target: MenuTarget) -> list[MenuAction]:
    if not target.hit:
        return []
    row = target.data          # 鍛戒腑琛岀殑鍓湰
    return [
        MenuAction("鎵撳紑", lambda: open_row(row), icon="external-link"),
        MenuAction("澶嶅埗璺緞", lambda: copy_path(row), shortcut="Ctrl+C"),
        MenuAction.line(),
        MenuAction("鍒犻櫎", lambda: delete_row(row), dangerous=True),
    ]

table.context_menu(row_menu)
```

- `MenuAction` 鏀寔 `icon`锛堟寜褰撳墠 token 鐫€鑹诧紝鎹㈣偆鑷姩閲嶇敾锛夈€乣shortcut`锛堣彍鍗曢噷鍙樉绀烘枃瀛楋紱鐪熸鎸夐敭鐢ㄤ笅闈㈢殑 `ShortcutBook`锛岄伩鍏嶅悓涓€鍔ㄤ綔鍦ㄥ涓彍鍗曢噷鍚勬敞鍐屼竴閬嶏級銆乣dangerous`锛堢敤閿欒鑹茬敾鍥炬爣锛夈€乣checked` + `group`锛堝悓缁勮嚜鍔ㄤ簰鏂ワ級銆乣separator=True`銆?
- `MenuTarget` 甯?`kind`锛坄table` / `tree` / `tabs`锛夈€乣key`锛堝彲瑙佽鍙?/ 鑺傜偣 id / 椤电 key锛夈€乣data`锛堣鍓湰 / `TreeNode` / 鏍囬锛夈€乣hit`锛堝彸閿槸鍚﹁惤鍦ㄧ湡瀹炴潯鐩笂锛夈€?
- 鍙抽敭钀藉湪**鏈€変腑**鐨勮 / 鑺傜偣 / 椤电涓婁細鍏堥€変腑瀹冿紝鑿滃崟閲岀殑銆岄€変腑椤广€嶆墠鍜岃涓轰竴鑷淬€?
- `data` 鏄懡涓椂鐨?*蹇収**锛屽埆鎶婂畠瀛樹笅鏉ュ綋鐘舵€佺敤锛涜闀挎湡鐘舵€佽鐢?`select_row` / `select_node` / `set_current`銆?
- 鑷繁鎺у埗寮瑰嚭鏃舵満锛堟墭鐩樸€佹爣棰樻爮锛夋椂鐢?`build_menu(actions, host=...)`銆?

## 鍒楃鐞?

鎸?ADR 0003 鐨勭害瀹氾紝鍒楃鐞?*鍗曠嫭鎴愭帶浠?*锛屼笉濉炶繘 `DataTable`銆俙DataTable` 鍙彁渚涘洓涓鍐欏彛锛?

```python
from psi6.ui import ColumnPicker

table.columns()               # 鍏ㄩ儴鍒楋紙鍚爣棰橈級
table.visible_columns()       # 褰撳墠鍙鍒楃殑 key锛屾寜鏄剧ず椤哄簭
table.set_visible_columns(["id", "name"])   # 闅愯棌鍏朵綑鍒?
table.column_menu(build)      # 缁欏垪澶存寕鍙抽敭鑿滃崟锛宼arget.kind == "columns"

picker = ColumnPicker()
picker.set_columns(table.columns())
picker.columns_changed.connect(table.set_visible_columns)
```

- **鏄鹃殣璧拌鍥惧眰**锛坄setColumnHidden`锛夛紝涓嶆敼 `_columns`锛屾墍浠?`cell_text(row, column)` 鐨勫垪鍙疯涔変笉鍙楀奖鍝嶏紱鍙湁**璋冨簭**鎵嶉噸鎺?`_columns`銆?
- `required=True` 鐨勫垪锛堥€氬父鏄富閿級涓嶅彲闅愯棌锛屽嬀閫夋琚鐢ㄣ€?
- **鏁版嵁鍒锋柊鍚庢樉闅愪笌椤哄簭浠嶅湪**锛歚set_rows` 閲嶅缓鍒楁椂涓嶈鐩栧垪绠＄悊璁捐繃鐨勭姸鎬併€?
- 鍒楀ご鍙抽敭鐢?`column_toggle_menu(columns, visible, on_toggle=...)` 灏卞湴鍕鹃€夛紝瀹屾暣闈㈡澘鎵嶇敤 `ColumnPicker`锛屼袱鑰呭叡浜悓涓€浠界姸鎬併€?
- `state()` / `set_state()` / `save_state()` / `restore_state()` 鎸佷箙鍖栧埌 `ConfigStore`锛堥粯璁?`columns.json`锛夛紱`set_state` 鍙寜鏂囦欢閲屽嚭鐜扮殑 key 閲嶆帓锛屾枃浠舵病鎻愬埌鐨勫垪鐣欏湪鍘熶綅銆?

## 甯哥敤閰嶆柟

- **琛ㄥ崟 + 缁撴灉琛?+ 鏃ュ織**锛歚pydantic_form` 鎺ユā鍨嬶紝`DataTable` 鎺ョ粨鏋滐紝`LogConsole` / `LogPanel` 鎺ユ棩蹇楋紝涓夎€呭悇鑷嫭绔嬨€侀潬鍥炶皟涓茶捣鏉ャ€?
- **鍑犱竾琛岀殑缁撴灉琛?*锛歚DataTable` 鍙瓨涓€浠借鏁版嵁锛岀瓫閫夊拰鎺掑簭鍙噸鎺?*鍘熷琛岀储寮?*锛堟棤鎿嶄綔鏃舵槸 `range`锛岄浂鎷疯礉锛夛紝瑙嗗浘閫氳繃 `fetchMore` 棣栧睆鍙戝竷 512 琛屻€佷箣鍚庢瘡鎵?256 琛屾寜闇€鍙栵紝涓嶇敤鑷繁鍐欏垎椤垫垨铏氭嫙婊氬姩銆俙visible_rows()` / `selected_rows()` / `cell_text()` 浠嶆寜鍏ㄩ儴鍙琛屽伐浣滐紝鎺掑簭鍜岀瓫閫変繚鐣欓€変腑琛屻€佸綋鍓嶈涓庢粴鍔ㄤ綅缃€?
- **鎵樼洏椹荤暀**锛歚app.run(window, tray=True)`锛涙病鏈夌郴缁熸墭鐩樻椂鍏抽棴鏈€鍚庝竴涓獥鍙ｅ嵆閫€鍑鸿繘绋嬨€傚乏閿湪绐楀彛鏈€灏忓寲鏃跺睍寮€瀹冦€俙add_action` 鍦ㄣ€岄€€鍑恒€嶅墠鍔犺嚜宸辩殑鑿滃崟椤癸紝`set_status` 鎶婄煭鐘舵€佸啓杩涙彁绀恒€?
- **鎮诞鐞?*锛歚app.run(window, float_ball=True)`銆傚渾鏍囩疆椤讹紝涓嶆斁杩涢〉闈㈠竷灞€锛涙嫋鍔ㄦ崲浣嶇疆锛屽崟鍑绘樉绀烘垨闅愯棌涓荤獥鍙ｏ紝鍙抽敭閫€鍑恒€備笉渚濊禆绯荤粺鎵樼洏銆俙set_status` 鍦ㄥ渾鏍囧彸涓嬭鍔犱竴涓富鑹茬偣銆傚畠涓嶄細鎶㈠墠鍙帮紝瑙佷笅闈㈢殑銆屾诞鍔ㄧ粍浠躲€嶃€?
- **娴姩缁勪欢**锛歚FloatingButton` 鏄?*绐楀彛鍐?*鐨勬偓娴叆鍙ｏ紙瀹夸富鐨勫瓙鎺т欢锛岄殢绐楀彛绉诲姩锛夛紱`FloatingToolbar` 鏄创杈瑰伐鍏锋潯锛堟敹璧峰彧鍓╂妸鎵嬶級锛沗DesktopFloatIcon` 鏄?*妗岄潰绾?*甯搁┗鍥炬爣锛堥《灞傜獥鍙ｏ紝涓荤獥鍙ｅ叧鎺夊悗浠嶅湪锛岀偣鍑讳笉鎶㈠墠鍙帮級锛沗RadialMenu` 鏄厜鏍囧鐨勭幆褰㈣彍鍗曪紝閰?`HeldRadial` 鍙仛銆屾寜浣忊€旂敥鏂瑰悜鈥旀澗鎵嬨€嶃€傚畠浠兘鐢?`ActionStore` 鍏变韩鍔ㄤ綔銆傝 pinpix 閭ｇ璐村湪妗岄潰涓婄殑鍦嗘爣锛岀敤 `DesktopFloatIcon`銆?
- **鍗曞疄渚?*锛歚single_instance=True` 鍔犻攣锛岄噸澶嶅惎鍔ㄥ彧婵€娲诲凡鏈夌獥鍙ｃ€?
- **璁颁綇鍑犱綍涓庤矾寰?*锛歚restore_geometry=True` 璇诲啓绐楀彛鍑犱綍锛沗remember_path` / `recalled_path` 璁扮晫闈㈣矾寰勫埌 `QSettings`銆?
- **閿洏鐒︾偣鐜?*锛氶粯璁ゅ叧闂€傞渶瑕佹椂鐢?`App(..., focus_ring=True)` 鎴?`app.set_focus_ring(True)`锛堣涓婁竴鑺傦級銆?
- **涓€娆℃墦寮€澶氫唤鏂囨。 + 璁颁綇闈㈡澘甯冨眬**锛歚TabView` 鎸?`key` 澶嶇敤鎺т欢銆佸彲鍏抽棴鍙噸鎺掞紝`Workspace.set_pane_visible` 鏄鹃殣鏍忥紝涓よ€呯敤 `save_state` / `restore_state` 鎶婃爣绛鹃『搴忎笌鍒嗘爮鏄鹃殣瀹藉害鍐欒繘 `ConfigStore`锛堣涓婁竴鑺傦級銆?
- **缁撴灉琛ㄧ殑鍙抽敭鎿嶄綔**锛歚table.context_menu(builder)`锛屽洖璋冮噷鐢?`target.data` 鎷胯銆佺敤 `target.key` 鎷垮彲瑙佽鍙凤紙瑙佷笂涓€鑺傦級銆?
- **璁╃敤鎴疯嚜宸遍€夌湅鍝嚑鍒?*锛歚ColumnPicker` 鎺?`DataTable.columns()`锛屽嬀閫夋樉闅愩€佷笂涓嬭皟搴忥紝`columns_changed` 鐩存帴鎺?`set_visible_columns`锛宍save_state` / `restore_state` 璁颁綇閫夋嫨锛堣涓婁竴鑺傦級銆?

## 绀轰緥

鍏堟墦寮€**绀轰緥鐢诲粖**鎸戜竴涓敤渚嬶紝鍍?web UI 閭ｆ牱鐪?psi6 鑳芥嫾鍑轰粈涔堬細

```powershell
python -m psi6 gallery
```

鐢诲粖鎸夈€屽叆闂?/ 鏁版嵁涓庝换鍔?/ 缁勪欢 / 鍦烘櫙銆嶅垎缁勫垪鍑虹敤渚嬪崱鐗囷紝鐐瑰紑鍗崇敤锛涘彸涓婅鍒囨崲娴呰壊 / 娣辫壊 / 绱у噾锛屾墍鏈夊凡寮€绐楀彛涓€璧锋崲鑲ゃ€備笁涓€屽満鏅€嶇敤渚嬶紙鏁版嵁鐪嬫澘銆佸亸濂借缃€佸嵆鏃跺璇濓級婕旂ず缁勪欢鎬庝箞鎷兼垚鐪熷疄鐣岄潰銆?

瀹夎鍚庡彲鍗曠嫭鏍稿鍚勭ず渚嬭兘鍚﹀惎鍔細

```powershell
python -m psi6.examples.minimal --check
python -m psi6.examples.task_job --check
python -m psi6.examples.custom_theme --check
python -m psi6.examples.task_status --check
```

`python -m psi6 kit` 鎵撳紑鏍蜂緥宸ヤ綔鍙帮紱`python -m psi6 kit --workbench` 鎵撳紑缁勪欢涓庝富棰橀瑙堬紱`python -m psi6 file_index` 鐪嬪紑濮?鍙栨秷/鐘舵€佹爮杩涘害/鏃ュ織濡備綍缁勫悎鍦ㄤ竴涓獥鍙ｉ噷銆?

鍏崇獥鍙ｃ€佺偣鍙栨秷銆佸簲鐢ㄩ€€鍑烘槸涓変欢浜嬨€?

## 鏁呴殰鎺掓煡

- **涓婚 / 鏍峰紡涓嶇敓鏁?*锛氬彧浠?`psi6` 鏍瑰寘鎴?`psi6.ui` 鍏紑妯″潡瀵煎叆锛涗笉瑕佷粠 `_` 绉佹湁妯″潡瀵煎叆锛屼篃涓嶈鍦ㄩ〉闈㈤噷鍐欏唴鑱?QSS锛坄python -m psi6 check` 浼氭姤 PSI005 / PSI004锛夈€傚叏灞€澶ф牱寮忚〃閲?`QPushButton#psi6X` 杩欑被 ID 瑙勫垯钀藉湪閫氱敤 `QPushButton` 涔嬪悗杩囪繙浼氳闈欓粯涓㈠純鈥斺€斾富棰樻寜閽竴寰嬬敤鎸夋帶浠?`setStyleSheet`锛屼笉瑕佸線鍏ㄥ眬琛ㄥ銆?
- **鐒︾偣鍑虹幇娴呰壊鍐呮**锛歈t 鍘熺敓鐒︾偣妗嗭紙`PE_FrameFocusRect`锛変笌 QSS 鐒︾偣鐜彔鍔犱細浜х敓娴呰壊鍐呮锛屼富棰橀噷鐢?`outline: none` 娑堥櫎锛涚劍鐐圭幆鍏抽棴鏃惰繖鏉′篃淇濈暀銆傛敞鎰?`QT_QPA_PLATFORM=offscreen` 涓嶇敾鍘熺敓鐒︾偣妗嗭紝楠岃瘉瑕佸湪鐪熷疄鏄剧ず骞冲彴鎶撳浘銆?
- **楂?DPI 妯＄硦**锛氬浘鏍囨寜 `devicePixelRatio` 鏍呮牸鍖栵紱楂?DPI 鍦?Windows 宸查獙璇侊紝鍏朵粬骞冲彴寰呰ˉ銆?

## 寮€鍙?

```powershell
uv sync --extra dev
uv run pytest
uv run pytest --cov=psi6   # 瑕嗙洊鐜囦綆浜?80% 浼氬け璐?
uv run ruff check .
uv run mypy
```

## 璁稿彲璇?

MIT锛岃 [`LICENSE`](LICENSE)銆?

## 鎺ョ潃鐪?

| 鏂囨。 | 鍐呭 |
| --- | --- |
| [`skills/psi6-desktop/SKILL.md`](skills/psi6-desktop/SKILL.md) | Agent 鍐欑獥鍙ｆ椂瑕侀伒瀹堢殑绾﹀畾 |
| [`skills/psi6-desktop/template/`](skills/psi6-desktop/template/) | 鏂伴」鐩鍒惰繖閲岋紝鍦ㄨ鐩綍鎵ц `python app.py --check` |
| [`docs/components.md`](docs/components.md) | 杩欎竴闃舵甯哥敤鐨?`psi6.ui` 鎺т欢娓呭崟 |
| [`docs/adr/0003-workbench.md`](docs/adr/0003-workbench.md) | 鏃楄埌鏂瑰悜銆傝壊鏉跨瓑涓変釜鍘熷瀷鐨勭湡瀹炵獥鍙ｉ€氳繃鍚庡啀鍐荤粨 |
| [`docs/adr/0002-roadmap.md`](docs/adr/0002-roadmap.md) | 0.5 / 0.6 鐨勫彂甯冮棬绂佷笌璺嚎 |
| [`MIGRATION.md`](MIGRATION.md) | 鍗囩骇鏃惰鏀圭殑璋冪敤 |
| [`CHANGELOG.md`](CHANGELOG.md) | 鐮村潖鎬у彉鏇翠笌鐗堟湰璇存槑 |
