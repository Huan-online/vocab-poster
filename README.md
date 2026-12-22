# vocab-poster

> 输入一个英语单词 → 一张三栏单词知识海报（音标 / 词族 / 搭配 / 辨析 / 易错 / 高考例句）。
> 可编辑、可打印、可导出，单个 HTML 文件离线就能用。

**它同时是一个给 AI agent 用的 skill**：把"一张好看的知识图"做成"一个可编辑的产品"——
JSON 模型驱动渲染 → 就地改每个字 → 打印 / 导出 / 发给别人。

**EN** — An agent skill for building an editable, single-file visual webpage (poster / infographic /
mind map) from a JSON model: model-driven rendering, in-place editing, optional LLM content
generation with a strict JSON contract, and a headless `#selftest` harness that proves it works.

[![verify](https://github.com/Huan-online/vocab-poster/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/Huan-online/vocab-poster/actions/workflows/verify.yml)

![单词分析海报生成器预览：vary 的三栏单词知识海报](assets/preview.png)

一句话概括这套方法：**数据模型驱动渲染，DOM 永远可以丢弃重建；内容引擎只负责产出模型；用 `#selftest` 证明它真的能用。**

## 为什么值得一份 skill

让 AI 写一个"能输入单词、出分析、还能改"的网页，失败模式高度集中：

| 常见失败 | 本 skill 的对策 |
|---|---|
| 内容写死在 HTML 里，用户改不了 | 一切先落进 `model`，编辑层只改数据（`data-p` 路径） |
| LLM 输出一次不对，整页白屏 | `extractJSON` → `normalizeModel` 兜底 → 一次修复重试 → `response_format` 降级 |
| 交付时只有一张截图，没人能验证 | `#selftest` 85 条真实断言 + `scripts/verify_webapp.py` 退出码 |
| 打印出来被切成两页 / Ctrl+P 空白 | 打印节点"克隆 + 按缩放后尺寸占位"，`beforeprint` 兜底 |
| 免费 API 缺字段却假装齐全 | 显式降级：空字段给「＋ 补充」按钮 + 一句人话提示 |

## 快速开始

```bash
# 1. 看成品：双击打开 examples/word-poster.html，输入单词 → 生成
#    默认引擎是「AI 精细版」，先点「API 设置」填一个 OpenAI 兼容 Key
#    （DeepSeek 可浏览器直连，只存本机）；不想填 Key 就选「词典基础版」或「空白模板」

# 2. 跑自检（需要 Python 3 + Chromium 系浏览器）
python3 scripts/verify_webapp.py examples/word-poster.html
# → 85 PASS / 0 FAIL   退出码 0
```

### 给 agent 用

把整个仓库放进 agent 的 skills 目录（Claude Code / Hermes / OpenClaw 都认 `SKILL.md`）。
要连目录一起拷 —— `SKILL.md` 里的 `references/`、`templates/`、`scripts/` 都是相对路径引用：

```bash
git clone https://github.com/Huan-online/vocab-poster.git
cp -r vocab-poster ~/.claude/skills/     # Claude Code
cp -r vocab-poster ~/.hermes/skills/     # Hermes（macOS / Linux；Windows 为 %LOCALAPPDATA%\hermes\skills\）
```

然后对这个 agent 说一句"做一个输入单词就生成可编辑知识海报的网页"，它会按 `SKILL.md` 的七步走。

## 目录

| 路径 | 内容 |
|---|---|
| [`SKILL.md`](SKILL.md) | 主文档：四层架构、七步流程、陷阱清单、验证方法 |
| [`references/schema-design.md`](references/schema-design.md) | 字段设计方法论：一格一字段、六种卡片形状、换题材怎么改 |
| [`references/llm-json-contract.md`](references/llm-json-contract.md) | 系统提示词全文、容错管线、端点与 CORS 实测 |
| [`references/verification-harness.md`](references/verification-harness.md) | 断言清单（示例 85 条）、无头命令矩阵、CI 片段 |
| [`references/pitfalls.md`](references/pitfalls.md) | 16 个坑的完整复盘（症状 → 根因 → 修法）+ 主题/署名/合订本等补充 |
| [`references/fallback-engines.md`](references/fallback-engines.md) | dictionaryapi / datamuse / 本地形态学 / 挖空题生成 |
| [`templates/app-skeleton.html`](templates/app-skeleton.html) | 能跑的最小骨架（渲染 + 编辑写回 + 自检） |
| [`templates/pack-columns.js`](templates/pack-columns.js) | 最矮列优先的分栏打包 + 重编号 |
| [`templates/selftest-block.js`](templates/selftest-block.js) | 自检块，粘贴即用，附常用断言写法 |
| [`templates/print-and-export.js`](templates/print-and-export.js) | 打印占位、`beforeprint` 兜底、导出 HTML 烘焙 |
| [`templates/model-schema.example.json`](templates/model-schema.example.json) | `vary` 的完整模型（可直接 import 验证） |
| [`scripts/verify_webapp.py`](scripts/verify_webapp.py) | 一条命令跑自检，退出码可直接进 CI |
| [`scripts/scan_privacy.py`](scripts/scan_privacy.py) | 上传前一键扫描：密钥串 / 本机路径 / 私人邮箱 / 图片元数据 |
| [`examples/word-poster.html`](examples/word-poster.html) | 完整产品：单词分析海报生成器（AI / 词典 / 空白三模式） |

## 架构（四层 + 一条旁路）

```
        ┌──────────── 内容引擎（旁路，可换） ────────────┐
        │  AI(JSON 契约) │ 词典(dictionaryapi) │ 模板    │
        └───────────────────────┬───────────────────────┘
                                ▼
   model (JSON) ──► render(model) ──► DOM ──► 打印 / PDF
        ▲                                │
        └──── data-p 路径写回 ── 编辑层 ◄──┘
                                ▼
                          导出 HTML / JSON
```

## 实测结论（写进 skill 的原因）

| 事实 | 结论 |
|---|---|
| `api.deepseek.com` 在 `file://` 页面里 POST 返回 401 JSON | 允许浏览器直连，可做纯前端 AI 产品 |
| `api.openai.com` 返回 `Failed to fetch` | CORS 被拦，必须走代理；错误文案要说明 |
| `dictionaryapi.dev` / `datamuse.com` 均 200 | 无 Key 也能出基础版 |
| `transform: scale()` 不改变布局尺寸 | 打印分页按未缩放算 → 必须显式占位 |
| `contenteditable` 空 div 仍有行盒 | 空字段要 `:empty{display:none}`，否则卡片虚高 |

## 许可

MIT — 见 [LICENSE](LICENSE)。作者 [@Huan-online](https://github.com/Huan-online)。
