# 免费降级引擎：词典 + 语料 + 本地形态学

目标：**没有 API Key 也能出一张"能看、能改"的海报**，并明确标出哪些格子需要人补。

## 1. dictionaryapi.dev

```bash
GET https://api.dictionaryapi.dev/api/v2/entries/en/vary
```

- 无需 Key，允许浏览器直连（实测 `file://` 下 200）
- 返回数组，常用字段：

| 字段 | 用途 |
|---|---|
| `phonetics[].text` | 音标（首个非空即可用，通常是美音） |
| `meanings[].partOfSpeech` | 词性（`verb`/`noun`/`adjective`/`adverb`…） |
| `meanings[].definitions[].definition` | 英文释义 → 填进 `head.gloss`（中文需另补） |
| `definitions[].example` | 例句 → `exam.items`，同时喂给挖空题 |
| `meanings[].synonyms` / `antonyms` | 同义/反义 → `family.items` |

**它给不了的**：中文释义、搭配的中文、易混词辨析、高考考点、词根词缀。这些必须留白或交给 LLM。

## 2. datamuse（语料搭配）

```bash
GET https://api.datamuse.com/words?rel_syn=vary&max=10     # 同义
GET https://api.datamuse.com/words?rel_ant=vary&max=6      # 反义
GET https://api.datamuse.com/words?rel_bga=vary&max=8      # 常跟在 vary 后面的词
GET https://api.datamuse.com/words?rel_bgb=vary&max=8      # 常出现在 vary 前面的词
```

- 返回 `[{word, score}, ...]`，按 score 降序，直接 `map(x=>x.word)`
- `rel_bga` 对动词特别有用：`vary` 的返回里就有 `from`、`in`、`widely` —— 正好是核心介词与程度副词
- 拼 pattern 时按词性决定顺序：动词 → `${w} ${x}`；名词 → `${x} ${w}`
- 拿不到中文，`cn` 留空，靠「＋ 例句 / 译文」按钮让人补

## 3. 本地形态学

免费引擎的最大加分项：**词形是确定性的，可以算出来**。规则 + 小表就够高中范围。

```js
const cvcEnd = w => /[^aeiou][aeiou][^aeiouwxy]$/.test(w) && w.length >= 3;

function thirdOf(w){
  if(IRREG_V[w]) return IRREG_V[w][0];
  if(/(s|x|z|ch|sh|o)$/.test(w)) return w + "es";
  if(/[^aeiou]y$/.test(w)) return w.slice(0,-1) + "ies";
  return w + "s";
}
function pastOf(w){
  if(IRREG_V[w]) return IRREG_V[w][1];
  if(/e$/.test(w)) return w + "d";
  if(/[^aeiou]y$/.test(w)) return w.slice(0,-1) + "ied";
  if(cvcEnd(w)) return w + w.slice(-1) + "ed";   // stop → stopped
  return w + "ed";
}
function ingOf(w){
  if(/ie$/.test(w)) return w.slice(0,-2) + "ying";        // lie → lying
  if(/e$/.test(w) && !/ee$/.test(w)) return w.slice(0,-1) + "ing"; // make → making
  if(cvcEnd(w)) return w + w.slice(-1) + "ing";           // run → running
  return w + "ing";
}
```

配套的 `pluralOf`（`s/x/z/ch/sh → es`、辅音+y → ies、`f/fe → ves`）、`compOf/supOf`（`y → ier`、CVC 双写、`e → r`）同理。

**不规则表**（按需扩到 100 条左右就覆盖高中范围）：

```js
const IRREG_V = { go:["goes","went","gone"], be:["is","was","been"], have:["has","had","had"],
                  write:["writes","wrote","written"], teach:["teaches","taught","taught"] };
const IRREG_N = { child:"children", foot:"feet", person:"people", analysis:"analyses" };
const IRREG_N_F = { knife:"knives", leaf:"leaves", life:"lives" };
const IRREG_ADJ = { good:["better","best"], bad:["worse","worst"], far:["farther","farthest"] };
```

**已知边界**（要在 UI 里提醒"可核对"，不要装作全对）：

| 词 | 规则产出 | 正确 | 处理 |
|---|---|---|---|
| photo | photoes | photos | `o` 结尾加 -s 的常见词，做小例外表 |
| prefer | prefered | preferred | 重音在末音节才双写，规则判不了 → 例外表 |
| travel | traveled | travelled（英式） | 英美差异，标注即可 |
| die | dieing | dying | 已由 `ie → ying` 覆盖 |
| 多词短语 | 各种错 | — | `isMulti(w)` 直接只给原形 |

## 4. 挖空题自动生成

例句是免费引擎少数"够用"的产出，把它变成练习：

```js
function clozeFrom(examples, w){
  const re = new RegExp("\\b" + w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\w*", "i");
  return examples.slice(0,4).flatMap(ex=>{
    const m = ex.match(re);
    return m && /[A-Z]/.test(ex[0]) ? [{ q: ex.replace(m[0], "______"), a: m[0], tip: "按句意填正确形式" }] : [];
  });
}
```

## 5. 降级话术（直接抄）

- 头部提示：`词典模式：释义为英文原义；中文释义、搭配辨析、考点建议用「AI 精细版」重新生成，或直接点文字补充。`
- 空格子：按钮 `＋ 例句 / 译文`、`＋ 释义 / 搭配`
- 易错点占位：`（词典模式未提供易错点：点「＋ 易错点」补充，或改用 AI 精细版生成）`
- 底部注释：`数据来源：dictionaryapi.dev / datamuse · 中文内容待补充`

**原则**：宁可让用户看见"这里缺"，也不要给一个看起来完整、实则错误的表格——教学材料尤其如此。
