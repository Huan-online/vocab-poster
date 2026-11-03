# 让 LLM 稳定产出可渲染的 JSON

## 端点与 CORS（浏览器直连实测）

从 `file://` 页面里 `fetch` 的结果（2026-11 实测）：

| 端点 | 结果 | 结论 |
|---|---|---|
| `https://api.deepseek.com/v1` | HTTP 401 + JSON 错误体 | **允许浏览器直连**（401 只说明 key 无效） |
| `https://api.openai.com/v1` | `TypeError: Failed to fetch` | CORS 被拦，浏览器里用不了 |

- 默认给 DeepSeek：`base=https://api.deepseek.com/v1`，`model=deepseek-chat`
- 同类兼容服务（月之暗面/通义/智谱）多数组可直连，但要实测
- 给用户的话术要准确：`Failed to fetch` 不是"代码坏了"，而是"CORS 或网络"，并把可行方案写进提示词

## 请求形状

```js
POST {base}/chat/completions
Authorization: Bearer <key>
{
  "model": "deepseek-chat",
  "temperature": 0.4,
  "messages": [{role:"system", content: SYSTEM}, {role:"user", content: "单词：vary"}],
  "response_format": {"type": "json_object"}
}
```

`response_format` 用 `json_object` 而不是 `json_schema`：前者兼容面更广。**但要在 400 时自动去掉它重试**（部分网关不支持）。

## 系统提示词（可直接用）

```text
你是资深高中英语教研员，擅长为中国高中生编写高考方向的词汇深度材料。
请针对用户给出的英语单词，输出**严格 JSON**（不要 Markdown 代码块、不要任何解释文字），字段如下：

{
 "word": "单词",
 "head": {"ipaUK":"英式音标含斜杠","ipaUS":"美式音标","pos":"词性，如 v. [I or T]",
          "gloss":"核心中文释义","cefr":"A1-C2 或空串","tags":["≤3 个标签"],"warn":"一句读音/用法提醒"},
 "forms": {"title":"词形变化 · 拼写规则",
           "items":[{"w":"原形","t":"原形"},{"w":"三单","t":"三单"},{"w":"过去式","t":"过去式"},
                    {"w":"过去分词","t":"过去分词"},{"w":"-ing","t":"-ing 形式"}],
           "rule":"一句话拼写要点，点明 y 变 i / 双写 / 去 e"},
 "family": {"title":"词族图谱","sub":"一句说明",
            "items":[{"form":"派生词","pos":"adj.","cn":"中文释义","en":"短搭配","flag":"只作定语时填"}]},
 "root": {"badge":"词根","title":"构词记忆法","root":"词根词缀","meaning":"词根含义",
          "note":"1-2 句说明与同根词","chant":"一句记忆口诀"},
 "collocations": {"title":"核心搭配","sub":"提示",
                  "items":[{"pat":"搭配（含介词）","cn":"中文","en":"地道例句","cnSentence":"译文"}]},
 "degrees": {"title":"搭配强度","high":[~4],"mid":[~4],"low":[~3],"note":"注意"},
 "usage": {"badge":"用法","title":"用法要点","items":[{"k":"标签","en":"英文用法","cn":"中文说明"}]},
 "contrast": {"title":"近义辨析","sub":"本词 + 易混词",
              "rows":[{"word":"易混词","pos":"词性","diff":"区别 + 判断依据"}]},
 "pitfalls": {"title":"易错点提醒","items":["中国学生真实易错点，写清 ✗ 与 ✓"]},
 "exam": {"title":"高考应用 · 写作替换",
          "items":[{"h":"场景","en":"例句","cn":"译文"}],"tags":["同义替换表达"]},
 "practice": {"title":"课堂练一练","sub":"说明","items":[{"q":"题目","a":"答案","tip":"解析"}]}
}

硬性要求：
1 全部字段都要有，缺内容用空数组或空串，不要编造不确定的知识点、考题或词源。
2 例句自然地道，贴合高中英语与高考写作/口语场景；每个例句都给中文译文。
3 forms 按词性给：动词 5 项；名词原形+复数；形容词原形+比较级+最高级；无变化就 1 项并在 rule 说明。
4 family 3–8 个真实派生词；collocations 4–8 条且必须含介词或固定结构；contrast 2–4 个；pitfalls 3–5 条；
  exam 2–4 条 + 3–6 个替换表达；practice 3–5 题。
5 degrees 只在能被程度副词修饰时填，否则三个数组留空。
6 音标用 IPA 带斜杠，英美不同就分别给。
只输出 JSON 本体。
```

## 容错管线（缺一不可）

1. **剥围栏**：`extractJSON()` 去掉 ` ```json `、取首 `{` 到末 `}`，再 `JSON.parse`
2. **合并兜底**：`normalizeModel(raw, word)` 以空白模板为底，`Object.assign` 覆盖，所有数组字段 `Array.isArray ? 用 : []`
3. **修复重试**：解析失败 → 把上次输出作为 `assistant` 消息回传 + "只输出合法 JSON"，再要一次
4. **能力降级**：HTTP 400 且用了 `response_format` → 去掉该字段重发
5. **超时**：`AbortController` 120s，超时文案要指出可能原因

```js
function extractJSON(txt){
  let s = String(txt||"").trim().replace(/^```(?:json)?/i,"").replace(/```$/,"").trim();
  const a = s.indexOf("{"), b = s.lastIndexOf("}");
  if(a >= 0 && b > a) s = s.slice(a, b+1);
  return JSON.parse(s);
}
```

## 成本与质量

- 1 个词的完整 JSON 约 3–6 KB，输出 token ≈ 1.5–3k；DeepSeek 单价下单次成本可忽略
- `temperature` 0.3–0.5：太高会把"搭配"编出来，太低会让例句千篇一律
- 质量评审只看两条：**例句是否地道**、**辨析是否给出判断依据**（"various 只作定语，后接复数"这种可操作的话，而不是"various 更书面"）
- 回归办法：`#selftest` 里 stub `fetch` 返回一段带围栏的残缺 JSON，断言渲染不崩（见 `verification-harness.md`）

## 给用户的自测路径

1. 设置面板填 Key → 点「测试连接」（打 `/models`）
2. 输入一个词 → 生成，若失败，错误信息必须能区分：**Key 错 / 余额不足 / CORS 或网络 / 模型名错**
3. 生成的 JSON 用「导出 JSON」看一眼，确认字段齐全再谈排版
