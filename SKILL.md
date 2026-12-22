---
name: vocab-poster
description: Use when building editable single-file visual webpages.
version: 1.0.0
author: "Huan-online"
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [html, visualization, teaching, single-file, llm-json, verification]
    related_skills: []
---

# Vocab Poster — 可编辑可视化网页 Skill

把"一张好看的知识图"做成"一个可编辑的产品"：**JSON 模型驱动渲染 → 就地编辑 → 可选 LLM 生成内容 → 无头浏览器自检 → 单文件交付**。
产物是一个 HTML 文件：双击就能用、能离线、能发给同事或学生。不含后端、数据库和构建步骤。
默认场景是英语教学材料（单词/语法海报、思维导图），但方法对任何"结构化知识的可视化"都成立。

## When to Use

- 用户说"我输入 X，页面就出现 X 的分析"，并且"内容我还要能改"
- 交付物必须是一个能独立打开的文件（离线、可转发、可打印）
- 想让 LLM 生成结构化内容，又不能让模型输出把页面搞崩
- 需要向用户证明"它真的能用"，而不是只给一张截图
- **不要用于**：多用户协作 / 需要登录与数据库 / 需要 SEO 的服务端页面；也不要用于一次性的静态图（那种情况直接出 SVG 或 PNG 更快）

## Prerequisites

- 一个 Chromium 系浏览器用于无头渲染：Windows 用 `msedge.exe`，macOS/Linux 用 `chrome` 或 `chromium`
- Python 3（跑 `scripts/verify_webapp.py`，仅标准库）
- 可选：OpenAI 兼容的 LLM 端点。**浏览器直连实测**：DeepSeek 可用；OpenAI 官方域被 CORS 拦
- Hermes 工具：`write_file`、`patch`、`terminal`、`read_file`、`vision_analyze`

## Architecture：四层 + 一条旁路

| 层 | 职责 | 关键约定 |
|---|---|---|
| 数据层 | 一个 `model` 对象（JSON）装下所有可显示内容 | 字段即版面，见 `references/schema-design.md` |
| 渲染层 | `render(model)` 清空容器后重建 DOM | 纯函数式：DOM 永远可以丢弃重建 |
| 编辑层 | `contenteditable` + `data-p="a.b.0.c"` 路径写回 model | 输入即改，500ms 防抖 autosave |
| 输出层 | 打印/PDF、导出 HTML（烘焙）、导出 JSON | 打印走"克隆 + 缩放占位" |
| 内容引擎（旁路） | LLM / 词典 / 空白模板，只负责产出 model | 引擎失败不能弄坏已有页面 |

**唯一铁律**：任何会显示的东西都必须先存在于 model。做不到这点，编辑、导出、重新生成都会互相打架。

## Procedure

1. **先写样例 model，不要先写 UI。**
   拿一个真实案例（如 `vary`）把每一格写成 JSON。
   *判据*：不看任何代码，只读这个 JSON 就能想象出成品版面。

2. **写 `render(model)` 与分栏打包。**
   卡片按"放进当前最矮的一列"贪心分配，列高差自然收敛；不要用固定行高。
   *判据*：3 列高度差 < 35%，且每一栏都没有明显断层（自检里有这条）。

3. **接编辑层。**
   只做三件事：`input` 事件写回、`Enter/Esc` 收尾、增删按钮改数组。
   *判据*：改一个字后 `model` 里对应字段变了，刷新页面还在。

4. **接内容引擎：AI → 词典 → 模板，逐级降级。**
   先定 JSON 契约（`references/llm-json-contract.md`），再做 `extractJSON` + `normalizeModel` + 一次修复重试。
   *判据*：故意回一段带 ```` ```json ```` 围栏、缺字段的内容，页面仍能渲染且不空白。

5. **接输出。**
   打印必须"克隆到打印区 + 外层按缩放后尺寸占位"；导出 HTML 必须把当前 model **烘焙**回文件里的字面量。
   *判据*：`--print-to-pdf` 输出恰好 1 页；导出的 HTML 换个浏览器打开就是改过的内容。

6. **写 `#selftest`（本 skill 的核心交付物）。**
   80 条以上真实断言（示例 85 条）：几何对齐、编辑写回、增删、分栏、引擎解析、导出、打印节点。
   *判据*：`scripts/verify_webapp.py` 退出码 0，标题为 `SELFTEST-ALL-PASS`。

7. **打磨交互与人话错误。**
   窄屏工具栏可横向滚动、空字段不占高度并给"＋ 补充"按钮、接口报错要说明是 Key 错还是 CORS 拦。
   *判据*：1280 宽下所有按钮可达；断网时提示能指导下一步动作。

## Quick Reference

在 Hermes 里用 `terminal(command="...")` 执行；改文件用 `patch`/`write_file`。

```bash
# 无头自检（跨平台封装，自动找浏览器）
python3 scripts/verify_webapp.py examples/word-poster.html

# 自己拼命令（Windows 示例）
msedge.exe --headless=new --virtual-time-budget=8000 --user-data-dir="$TEMP/shot" \
  --window-size=1400,900 --dump-dom "file:///abs/path/app.html#selftest"

# 截图（宽高要大于设计稿，避免把底部裁掉；2x 出印刷级）
msedge.exe --headless=new --force-device-scale-factor=2 --window-size=1580,1600 \
  --screenshot="out.png" "file:///abs/path/app.html"

# 打印页数（=1 才算对）
msedge.exe --headless=new --print-to-pdf="out.pdf" --no-pdf-header-footer "file:///abs/path/app.html"
grep -c "/Type /Page" out.pdf
```

## Pitfalls

症状 → 根因 → 修法，全部来自真实踩坑。下面是**最常复发的 10 条**，完整 16 条见 [`references/pitfalls.md`](references/pitfalls.md)：

1. **中心节点跑到画布外**：用了不存在的 `layout.CX`，`left:undefinedpx` 让元素退回静态流位置。→ 布局常量集中放一个 `GEO` 对象；把几何断言写进自检（2px 容差），截图看不出的一律靠断言。
2. **卡片莫名很高**：`contenteditable` 的空 div 在 Chromium 里仍有一个行盒，`:empty` 也不为 0。→ `.ex:empty{display:none}` + 缺内容时给「＋ 例句」按钮。
3. **打印被切成 2 页**：`transform: scale()` 不改变布局尺寸，分页按未缩放的尺寸算。→ 外层容器显式设成**缩放后**的宽高并 `overflow:hidden`。
4. **Ctrl+P 打出空白页**：内容只在点按钮时才放进打印区。→ 在 `beforeprint` 里构建打印节点；`afterprint` 清理。
5. **自检出现假失败**：① 用视觉坐标断言（`offsetLeft` 不含 `translate(-50%)`）；② 检测字符串把自己写进了被测源码（`/pitch:50/` 命中它自己）。→ 用布局坐标；检测用运行时动态值（`JSON.stringify(model).slice(0,80)`）。
6. **LLM 输出不可用**：代码块围栏、缺字段、纯 Markdown 解释。→ `extractJSON` 去围栏取首尾大括号、`normalizeModel` 合并空白模板兜底、失败重试一次、HTTP 400 时去掉 `response_format` 再试。
7. **OpenAI 官方接口请求失败**：浏览器 CORS 被拦，报 `Failed to fetch`。→ 默认 DeepSeek 等允许直连的兼容端点，并在错误文案里直说原因。
8. **中文标签挤爆卡片**：按 Latin 的 0.55em 估宽，中文要 1em。→ 中文按 1em 计宽（不要用 Latin 的 0.55em），放不下就纵向堆叠而不是缩字号。
9. **假装词典能给全部内容**：词典 API 给不出"搭配的中文"和"考点"。→ 降级要显式：空缺处给补全按钮和一句"用 AI 精细版或手动补充"。
10. **编号乱序**：编号绑在创建顺序上，分栏后阅读顺序错乱。→ 分栏完成后按"先列后行"重新编号。

## Verification

- 机械层：`python3 scripts/verify_webapp.py <file>` → 逐条 PASS/FAIL + 退出码（可直接进 CI）
- 视觉层：截图后 `vision_analyze`，只问"有无重叠/裁切/错位"，不要问"看起来好不好"
- 打印层：页数 = 1；PDF > 100KB 说明是矢量文本而非空白页
- 端到端：无 Key 时用 stub `fetch` 跑一次 AI 链路；有网络时真机跑一次词典模式
- 交付层：导出的 HTML 用**另一个**浏览器打开，确认内容一致

## Files

- `references/schema-design.md` — 字段设计方法论 + 完整示例 schema + 换题材怎么改
- `references/llm-json-contract.md` — 系统提示词全文、容错解析、重试与超时、端点实测
- `references/verification-harness.md` — 自检模板、断言清单（示例 85 条）、无头命令矩阵
- `references/pitfalls.md` — 16 个坑的完整复盘与代码修正
- `references/fallback-engines.md` — dictionaryapi / datamuse 用法、字段映射、形态学规则
- `templates/app-skeleton.html` — 能跑的最小骨架（渲染 + 编辑 + 自检）
- `templates/pack-columns.js` — 最矮列优先的打包算法
- `templates/selftest-block.js` — 自检块，粘贴即用
- `templates/print-and-export.js` — 打印占位与"烘焙导出"
- `templates/model-schema.example.json` — `vary` 的完整 model
- `scripts/verify_webapp.py` — 一条命令跑自检并给出退出码
- `scripts/scan_privacy.py` — 上传前扫描：密钥串 / 本机路径 / 私人邮箱 / 图片元数据
- `examples/word-poster.html` — 完整产品：单词分析海报生成器
