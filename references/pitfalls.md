# 十六个坑的完整复盘

每条：**症状 → 根因 → 修法 → 如何防止复发**。全部来自"单词分析海报生成器"的真实开发过程。

---

## 1. 中心节点跑到画布左侧外

**症状**：截图里 `vary` 卡片贴着左边缘，连线从页面外飞进来；其它卡片位置正常。
**根因**：`c.style.left = layout.CX + "px"`，而 `layout` 里只有 `CY`，没有 `CX` → 字符串 `"undefinedpx"` 被浏览器忽略 → 绝对定位元素退回**静态流位置**（0,0）。
**修法**：布局常量单独放 `GEO = {CX:900, ...}`，渲染只用 `GEO.*`；渲染层不依赖 `layout` 里"顺手"的字段。
**防复发**：

```js
check("中心节点水平居中", Math.abs(cEl.offsetLeft - GEO.CX) <= 2);
check("中心节点不压右侧枢纽", (cEl.offsetLeft + cEl.offsetWidth/2) < GEO.R_HUB_LEFT);
```

> 教训：`undefined` 拼进样式字符串不会报错，只会静默退回默认布局。凡是拼 CSS 字符串的字段，都要有断言或兜底默认值。

---

## 2. 卡片莫名很高，里面全是空白

**症状**：词典模式下每个搭配行有 60–90px 高，但只有一个词条。
**根因**：`.ex` / `.cn` 是 `contenteditable`，即使内容为空，Chromium 也会给它一个行盒（≈16px）。两条相加就把行撑高一倍。
**修法**：

```css
.co .ex:empty, .co .cn:empty, .fam .m:empty, .fam .e:empty { display: none; }
```

同时给"字段缺失"的条目一个补全入口，避免用户无从下手：

```js
if(!it.en && !it.cnSentence){
  const b = document.createElement("button");
  b.className = "fillbtn"; b.textContent = "＋ 例句 / 译文"; b.dataset.fill = "collocations.items." + idx;
  r.appendChild(b);
}
```

**验证**：`row h` 从 64 → 47（诊断时直接在 `#selftest` 里打印 `getBoundingClientRect().height`）。

---

## 3. 打印被切成两页 / 第二页只有一点点

**症状**：A3 横向打出来是 2 页，第二页只有零星内容。
**根因**：用 `transform: scale(0.69)` 缩小输出，但**transform 不改变布局尺寸**，分页仍按 1580×1500 的原始布局切。
**修法**：外层容器显式设成缩放后的宽高，并 `overflow:hidden`：

```js
const scale = Math.min(1, 1540/1580, 1070/h);   // A3 横向 6mm 边距 @96dpi
outer.style.width  = Math.round(1580*scale) + "px";
outer.style.height = Math.round(h*scale) + "px";
clone.style.width = "1580px";
clone.style.transformOrigin = "top left";
clone.style.transform = `scale(${scale})`;
```

**验证**：`--print-to-pdf` 后数 `/Type /Page`；页数必须为 1，且 PDF > 100KB（说明是矢量文本不是空白页）。

---

## 4. Ctrl+P 打出空白页

**症状**：点「打印」正常，用户自己按 Ctrl+P 却是白纸。
**根因**：打印内容只在按钮点击时才塞进 `#printArea`；而打印样式 `@media print` 把主视口 `display:none` 了。
**修法**：

```js
window.addEventListener("beforeprint", ()=>{
  const area = document.getElementById("printArea");
  if(!area.firstChild) area.appendChild(buildPrintNode());
});
window.addEventListener("afterprint", ()=>{ document.getElementById("printArea").innerHTML = ""; });
```

**教训**：任何"只能通过我写的按钮完成"的功能，都要问一句"用户用原生方式做会怎样"。

---

## 5. 自检的两种假失败

**症状 A**：`中心节点水平居中` 一直 FAIL，但肉眼看是居中的。
**根因**：`.center` 用 `translate(-50%,-50%)`，`offsetLeft` 返回的是**布局**坐标（就是 `CX`），再减半个宽度当然不对。
**修法**：布局断言用布局坐标；要验证"视觉居中"就单独算 `offsetLeft + width/2` 并和"视觉中心"比。

**症状 B**：`烘焙后模型为 JSON 形式` 永远 FAIL，但导出文件其实是好的。
**根因**：断言里写了字面量 `/pitch:50/`，而这段断言的源码本身就包含 `pitch:50`。
**修法**：用运行时动态值判断：

```js
const jsModel = JSON.stringify(model);
check("烘焙后模型为 JSON 形式", bakedSrc.includes(jsModel.slice(0, 80)) && bakedSrc.includes(jsModel.slice(-40)));
```

**教训**：自检的自指（self-reference）是最常见的假失败来源，比真 bug 更耗时间。

---

## 6. LLM 输出把页面打穿

**症状**：有时整页空白；有时字段显示 `undefined`；有时报 `JSON.parse` 错。
**根因**：模型加了 ```` ```json ```` 围栏、前后写了"好的，以下是…"、或漏了 `degrees` 这种"看起来不重要"的字段。
**修法**：四道闸——
1. `extractJSON`：剥围栏 + 取首尾大括号
2. `normalizeModel`：以空白模板为底合并，数组字段强制 `Array.isArray`
3. 一次修复重试：把坏输出回传，明确要求"只输出合法 JSON"
4. `response_format` 被拒（HTTP 400）时去掉该字段重试

**验证**：stub `fetch` 返回**带围栏且缺字段**的 JSON，断言页面仍正常渲染。

---

## 7. 浏览器里调 LLM 全部失败

**症状**：无论填什么 Key 都 `TypeError: Failed to fetch`。
**根因**：`api.openai.com` 不允许浏览器跨域直连；`file://` 页面没有 origin 可以注册。同理，某些国内网关也会拦。
**修法**：默认 DeepSeek（实测可直连），错误文案写清"这是 CORS/网络，不是你的 Key 或代码问题"，并给出替代方案（换允许直连的兼容服务 / 本地代理）。
**验证**：故意用无效 Key 请求一次——能拿到 `HTTP 401 + JSON 错误体` 就说明链路是通的。

---

## 8. 中文标签挤爆卡片

**症状**：英文版刚好，换成中文后文字溢出卡片、右边缘被切。
**根因**：按 Latin 的 0.55em 估字符宽，中文全角要 1em，估计值偏小 ~45%。
**修法**：中文按 1em 计；实在放不下就纵向堆叠，而不是缩字号（详见 `cjk-visual-authoring`）。
**验证**：`vision_analyze` 放大最长的那个标签，看它有没有越过边框。

---

## 9. 假装降级引擎能给全部内容

**症状**：词典模式生成的卡片"看起来齐"，但每条搭配的中文都是空的、辨析是空的，用户以为功能坏了。
**根因**：免费词典 API 只能给音标/释义/例句/同义反义，给不出"搭配的中文"和"考点"。
**修法**：降级要**显式**——空字段留「＋ 例句」按钮，头部一句提示"用 AI 精细版重新生成，或点文字补充"，不装作齐全。
**教训**：能力边界写进 UI，比写进文档有效。

---

## 10. 编号乱序

**症状**：①③⑧ 挤在第一列，②⑥ 在第二列，读者找不到顺序。
**根因**：编号按"创建卡片"的顺序发，但卡片随后被分栏算法挪了位置。
**修法**：分栏结束后按"先列后行"重新编号：

```js
let k = 1;
cols.forEach(col => [...col.children].forEach(card => {
  if(card.dataset.sec === "root") return;      // 词根卡用文字徽标
  const n = card.querySelector(".stitle > .num");
  if(n && !n.isContentEditable) n.textContent = String(k++);
}));
```

---

## 11. 弹窗里的复选框被撑成大方块

**症状**：`.modal input{width:100%;height:32px}` 也命中了 `input[type=checkbox]`，每个复选框变成一整块，标签文字被挤到下一行，界面像坏了。
**修法**：

```css
.chips input[type="checkbox"]{width:14px;height:14px;margin:0;flex:0 0 auto;accent-color:#4338ca;}
```

**教训**：给弹窗里的文本输入写 `input{...}` 前先问一句"这里面会不会有 checkbox / radio / file"。要么用 `input:not([type=checkbox])`，要么给复选框专用规则。这个 bug 只在"真的去点开那个面板"时才会暴露——又一个"截图自检救不了、必须点一遍"的例子。

## 12. 撤销/重做的最小实现（约 30 行）

不需要命令模式，也不需要 diff：

```js
let undoStack = [], redoStack = [];
function snapshot(){                      // 改动前调用
  const cur = JSON.stringify(model);
  if(undoStack[undoStack.length-1] === cur) return;   // 去重
  undoStack.push(cur); if(undoStack.length > 40) undoStack.shift();
  redoStack.length = 0;
}
function undo(){
  if(!undoStack.length) return;
  redoStack.push(JSON.stringify(model));
  model = JSON.parse(undoStack.pop()); render(); autosave();
}
```

两个关键细节：
- **何时快照**：`focusin` 到可编辑元素时存一次 = "一次编辑 = 一次撤销"，避免逐字符刷栈；
- **别抢 Ctrl+Z**：当焦点在 `contenteditable` / input 里时直接 `return`，让浏览器原生撤销生效，否则输入体验会崩。

```js
if(mod && e.key.toLowerCase()==="z"){
  if(e.target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) return;
  e.preventDefault(); e.shiftKey ? redo() : undo();
}
```

---

## 13. JS 字符串或注释里出现 `</script>`，整个脚本被截断

**症状**：页面只剩静态外壳（工具栏在、海报空白），无任何控制台报错，`#selftest` 也不出日志。
**根因**：HTML 解析器遇到 `</script` 就结束脚本块——无论它出现在字符串、模板字面量还是注释里。写测试用例"验证 `</script>` 转义"时，把这段字面量写进了被测文件的源码，于是文件自己先被截断了。
**定位**（30 秒）：

```bash
python3 - <<'PY'
import re, pathlib
s = pathlib.Path("app.html").read_text(encoding="utf-8")
block = re.findall(r"<script>(.*?)</script>", s, re.S)[-1]
pathlib.Path("_main.js").write_text(block, encoding="utf-8")
print(len(block))
PY
node --check _main.js        # 语法错会直接指到被截断的那一行
```

**修法**：
- 测试/代码里需要这个字符串时拼接：`"<" + "/script>"`
- 把模型烘焙进导出文件时转义 `<`：`JSON.stringify(m).replace(/</g, "\u003c")`
- 导出 HTML 时顺手清掉 `document.getElementById('toast').classList.remove('on')` 与 `.modal.on`

## 14. 批量打包：60 行写一个 store 模式的 ZIP

不需要任何库。关键只有四处：本地头（30B）、中央目录（46B）、EOCD（22B）、CRC32。

- 文件名用 `new TextEncoder().encode(name)`，标志位写 `0x0800` 才能让 Windows/macOS 正确显示中文名；
- 压缩方法填 `0`（store），`compressed == uncompressed == 字节数`；
- CRC32 查表法即可（`0xEDB88320` 多项式），写错会被解压软件判"文件损坏"；
- 中央目录里的 `relative offset of local header` 必须等于该文件本地头之前的累计字节数。

**验证方式（务必做一次）**：在自检里把 ZIP 的 base64 塞进隐藏 `<pre>`，取出后用 Python 复核：

```python
z = zipfile.ZipFile(io.BytesIO(base64.b64decode(b64)))
assert z.testzip() is None                 # CRC 全对
assert "adapt-poster.html" in z.namelist()  # 条目齐全
```

## 15. 导出的 HTML 会带上"当前文档里存在的一切"

克隆 `documentElement` 导出时，任何注入过的脚本、打开的弹窗、正在显示的 toast 都会进入产物：测试夹具的 `<script>` 被一起烘焙，导致导出文件一打开就自己再跑一遍批量生成。**对策**：
- 注入式夹具在开始前自删：`document.currentScript.remove()`
- 导出前清理瞬态状态：`.modal.on` 去掉、`#toast` 去掉 `on`
- 自检断言"导出物里没有注入的夹具字符串"，把这条例外挡住

### 撤销的可发现性：toast 里带「撤销删除」+ 顶栏按钮

Ctrl+Z 只有键盘党知道。面向非技术用户（教师、编辑）时补两样：

1. **删除后给一条带按钮的提示**（8 秒）——人在删除瞬间注意力就在那里：

```js
snapshot();                                   // 先存快照
const removed = arr.splice(idx, 1)[0];
render();
toast("已删除「" + describeItem(removed) + "」", 8000,
      { label: "撤销删除", fn: undo });        // toast 支持第三个参数
```

2. **顶栏常驻「↶ 撤销」按钮**，并把"没东西可撤"时置灰：

```js
u.disabled = !undoStack.length || undoStack[undoStack.length-1] === JSON.stringify(model);
```

两个细节容易漏：
- `#toast` 默认 `pointer-events:none`，带按钮时必须临时改成 `auto`，否则按钮点不动；
- 按钮状态要在 `render()` 里同步一次（snapshot 发生在改动**之前**，那时栈顶还等于当前模型，算出来永远是"不可撤销"——我第一版就卡在这）。

删除了确认弹窗（`confirm`）反而更顺：有撤销兜底，`confirm` 只是打断操作。

### 删整张卡片 + 撤销历史面板

- **删卡片 = 清空该板块的数据**（`items = []` / 清空字段），渲染层「数组为空就不出卡片」的规则自然生效，撤销靠同一份快照；不需要 `display:none` 之类的外挂状态。
- **历史面板**：给每个快照带 `{label, s}`，面板按 `undoStack` 倒序显示，点第 k 条 = `undo(k+1)` 步。
- **去重陷阱**：`snapshot()` 在状态未变时直接 return，会让"第一次操作"的标签丢失（面板里只剩「初始状态」）。修法：命中重复时把栈顶标签改成本次动作名。

```js
if(undoStack.length && undoStack[undoStack.length-1].s === cur){
  if(label) undoStack[undoStack.length-1].label = label;   // 让历史说得清
  return;
}
```

- 标签写具体："删除卡片「近义辨析」""编辑「核心搭配」"比 "编辑""撤销" 有用得多——历史面板的价值全在标签。


### 撤销要覆盖"整个文档状态"，不是只覆盖"删东西"

只把 `model` 放进撤销栈，会出现这些"撤不回去"的操作：改列数、改字号、换主题、换纸张、隐藏板块、调整板块顺序（顺序存在另一个变量里）。用户的感知是"撤销按钮只对删除有效"。

**做法**：一步 = 一次完整的文档状态快照：

```js
function stateStr(){ return JSON.stringify({ m: model, v: viewCfg, o: sectionOrder }); }
```

撤销/重做时三样一起还原，并在还原后补 `applyPaper()`（纸张会改 `@page`）与 `render()`。
凡是改变这三样之一的入口都要先 `snapshot("可读的标签")`——特别是"版面"弹窗的「应用」（要区分"更改版面设置"和"隐藏/显示板块"两种标签）。

**仍然不进撤销栈的**：缩放/平移、搜索高亮、展开的弹窗——它们是浏览动作，不是文档状态；进栈只会让 Ctrl+Z 变得莫名。

---

## 16. 批量任务的成果：不要只给"一堆同构文件"

第一版批量只产出"N 个 HTML + N 个 JSON"，对老师（非技术用户）是低价值交付：每个 HTML 90 KB（同一个应用的重复拷贝）、要逐个打开、不能整本打印、也没有一览。

改成"一次生成，五种成果"（同一份数据，按使用场景各自成文）：

| 成果 | 文件 | 解决什么 |
|---|---|---|
| 合订本 | `book.html` | 所有词拼成一份，**每词一页**，可整本打印 / 另存 PDF；文件里自带纸张选择与缩放脚本 |
| 总览表 | `overview.html` | 一页看完 N 个词（音标 / 词性 / 释义 / 3 条搭配 / 首条易错），A4 横向 |
| 练习单 | `practice.html` | 只抽各词 `practice`，题目一页 + 答案另起一页，可直接印发 |
| 词表 | `words.csv` | UTF-8 带 BOM，Excel / WPS 直接打开（列：词 / 音标 / 词性 / 释义 / 词族 / 搭配 / 易错 / 例句） |
| 单页 HTML | `<word>-poster.html` | 保留可编辑版，给需要继续改的场景（体积大，可选） |

实现要点：

- **合订本复用 `render()`**：把 `model` 换成词模型 → 渲染 → 取 `#sheet .sheet` 的 outerHTML → 换回原模型再渲染。不要为此再写一套渲染器。
- **静态交付件要"去交互"**：`querySelectorAll(".del,.addrow,.delcard,.secmove,.fillbtn")` 删掉、`contenteditable` 与 `data-p` 去掉，否则书里全是点不动的按钮；"点「＋ 易错点」补充"这类提示也要改写成静态措辞。
- **合订本自带 fit 脚本**：每页按所选纸张缩放（`section.page` 宽高设成缩放后的占位尺寸，否则分页仍按原尺寸切，与前面"打印占位"是同一个坑）。
- **屏幕预览要 fit 窗口**：`#bookPages{zoom: min(1, (winW-36)/1580)}`，并在 `beforeprint` 里 `zoom:1`，否则一打开只看到半页。
- **占位文案要过滤**：降级引擎写的"（词典模式未提供…）"在总览表/CSV 里是噪音，按前缀过滤掉。

> 一句话：**批量"生成"之后，还要替用户把结果"排版成可交付物"**——同一份数据，按"看全部 / 印整本 / 做题 / 进 Excel"四种用途各出一份，才算完成。


### 表格类成果：别偷偷截断

总览表第一版为了"一行放得下"，把易错点截到 46 字并加了省略号（`pit.slice(0,46) + "…"`），而且只取了第一条 —— 使用者看到的就是"看不全"。表格列宽是排版问题，信息完整性是另一回事，**不能拿截断去换排版**：

- 全部条目都列出来，用编号 `1. 2. 3.` + `<br>` 分隔；
- 给该列一个明确宽度（如 34%）、字号 11.5px、行高 1.6，让它自然换行、撑高行；
- 行变高是正常的，打印会分页，不需要"控制在一页"。

（CSV 里本来就是全文；Excel 里看着被切只是列宽，双击列边界或开「自动换行」即可。）


### 撤销/重做要成对出现，且两个按钮的状态都要同步

只有「撤销」按钮、重做只能靠 Ctrl+Shift+Z，用户会问"为什么不能前进"。成对出现的规则：

- 顶栏固定为 `↶ 撤销`（带历史 ▾）和 `↷ 前进`，中间不要隔别的按钮；
- **两个按钮各自置灰**：`btnUndo.disabled = !undoStack.length`、`btnRedo.disabled = !redoStack.length`，且都要在 `render()` 里刷新（因为很多动作不走显式快照）；
- `snapshot()` 里清空 `redoStack`——一旦有新编辑，"前进"历史就作废，按钮应立刻变灰；
- 多一个按钮意味着顶栏要多出 ~70px：把响应式断点从 `max-width:1260` 提前到 `~1500`（缩 padding/字号/输入框宽度），否则 1440 屏上最后一个「打印」会被挤出可视区。


### 署名/水印：放两处，且必须是"渲染产物"

给产品打一个个人 logo（如 `YOURNAME`）时，落脚点有两个，缺一不可：

1. **顶栏**：logo 文字后面跟一个小胶囊徽标（渐变底 + 白字），`title` 给全称；宽度只占 ~44px，注意和响应式断点一起算。
2. **海报内部**：作为 `.sheet` 的**最后一个子元素**（`root.appendChild(sigEl())`），不能放在页面壳里 —— 只有放进去，打印克隆（`buildPrintNode` 克隆 `#sheet`）、导出 HTML、批量合订本 `book.html` 才会自动带上它，不用各自再写一遍。

两个坑：

- 把名字提成常量 `const LOGO_NAME = "YourBrand"`（顶栏徽标 `#logoBrand` 与 `sigEl()` 都读它）：示例文件改成占位名、自检断言与常量比对，发布前一行就能换掉；**`assets/preview.png` 也要用示例版重新截图**，否则截图里还是真名。
- 深色主题要单独设颜色（`#sheet[data-theme="dark"] .sig{color:#94a3b8}`），默认的 `--muted` 在 `#101828` 上几乎看不见；
- 署名叫"最后一行"，会被 `#viewport` 底部 26px 的固定提示条挡住一半 —— 截图核查时**必须滚到底**（`viewport.scrollTop = scrollHeight`）才看得见，不然会误判成"没渲染出来"。


### 主题别用内联样式切：整块走 CSS，并用"对比度审计"当自检

第一版深色主题是在 `applyTheme()` 里 `querySelectorAll(...)` 逐个节点写 `style.color/background`。结果必然漏：`易错点`、`词根词缀`、`文化/提示` 仍是浅底，而字被改成浅色 —— 就是"白底白字"。两个硬伤：

- 手写选择器清单总有漏项，而且新增卡片时没人会想起回来补；
- **JS 里也可能有内联样式**：搭配中文小注就是 `sp.style.cssText = "...color:#64748b..."`，CSS 里写多高优先级的 `#sheet[data-theme="dark"] .co .pat span{color:…}` 都盖不过内联（除非 `!important`）。切换主题前先搜 `cssText` / `.style.color`。

正确做法：

1. `applyTheme()` 只做两件事：设 `sheet.style.background` 与 `--paper`；
2. 深色规则集中写成 `#sheet[data-theme="dark"] .card{…}` 一大块（按卡片分节注释），用 `#sheet` 前缀保证优先级；
3. **把"对比度审计"写进自检**（`contrastAudit(theme)`）：遍历 `#sheet *` 里有文字的元素，`getComputedStyle` 取 `color`，向上逐层合成 `backgroundColor` 得有效背景（遇到 `backgroundImage` 渐变就跳过，如 `.head`），按 WCAG 算对比度（正文 < 4.5、大字/粗体 < 3 记为不达标），三个主题各断言"不达标 0 处"。

这样下次改配色、加卡片，跑一遍自检就知道有没有"看不清"的地方，不用人眼盯截图。


### 合订本：页框固定成纸张尺寸，且"先在设计宽度下量高度再缩放"

合订本默认纸张改成 **A4 横向**时有两个坑：

1. **每页设成固定页框**（`section.page{width:1078px;height:748px;overflow:hidden}`，由 `fitAll()` 按所选纸张写死），否则每页高度跟着内容走，一叠页面长短不齐，不像"一本书"。
2. **量高度前先把 `.sheet` 宽度设回 1580**。合订本里 `.sheet` 的直接父元素是 1078 宽的页框，不设宽度就按 1078 重排 → 高度虚高（1473 → 2500+）→ `k=min(1078/1580, 748/h)` 退到 0.25，画面上就是"页面中间一条窄竖条"。把 `s.style.width='1580px'` 写在 `offsetHeight` 之前即可（缩放用 `transform`，不影响布局）。
3. 缩放系数 `k` 由 `min(纸宽/1580, 纸高/设计高)` 决定：示例海报 1580×1473，A4 横向 k≈0.52（正文 11.5px→6px ≈ 4.3pt），也就是**字号只有 A3 的一半**——A4 横向的可印面积就是 A3 的一半，这是数学限制。真要可读，只能把"每词一页"改成"每词两页"（按栏拆分）。
