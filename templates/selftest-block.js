/**
 * 自检块：把页面变成"可自动验证的产物"。
 *
 * 接入方式：把这个文件的内容粘到页面 <script> 末尾（或 <script src> 引入），
 * 然后访问 app.html#selftest —— 结果写进 <pre id="log">，document.title 变成
 * SELFTEST-ALL-PASS / SELFTEST-FAIL，供 scripts/verify_webapp.py 读取。
 *
 * 用法：
 *   runSelftest([
 *     ["渲染出 3 条搭配", () => document.querySelectorAll(".row").length === 3],
 *     ["编辑写回", () => { ...改DOM并派发input...; return model.x === "y"; }],
 *   ]);
 */
function runSelftest(checks, opts) {
  opts = opts || {};
  if (location.hash !== "#selftest") return;

  const log = document.getElementById(opts.logId || "log");
  if (log) log.style.display = "block";

  const results = [];
  const ck = (name, ok) => results.push((ok ? "PASS " : "FAIL ") + name);

  const finish = (extra) => {
    const lines = results.concat(extra ? [extra] : []);
    if (log) log.textContent = "SELFTEST\n" + lines.join("\n");
    const ok = results.every((x) => x.startsWith("PASS")) && (!extra || extra.startsWith("PASS"));
    document.title = ok ? "SELFTEST-ALL-PASS" : "SELFTEST-FAIL";
  };

  // 破坏性操作（删除等）要跳过确认框
  window.confirm = () => true;

  for (const [name, fn] of checks) {
    let ok = false;
    try { ok = !!fn(); } catch (e) { ok = false; ck(name + "（异常：" + e.message + "）", false); continue; }
    ck(name, ok);
  }
  finish();
}

/* ---------------- 常用断言（直接抄） ----------------
 *
 * 几何（注意：offsetLeft 是布局坐标，不含 transform）
 *   ["中心节点水平居中", () => Math.abs(el.offsetLeft - GEO.CX) <= 2]
 *   ["中心不压右侧枢纽", () => el.offsetLeft + el.offsetWidth / 2 < GEO.R_HUB_LEFT]
 *
 * 编辑写回
 *   const p = document.querySelector('.row .pat');
 *   p.textContent = "vary in + 方面"; p.dispatchEvent(new Event("input", {bubbles:true}));
 *   ["编辑写回 model", () => model.collocations.items[0].pat === "vary in + 方面"]
 *
 * 增删（先记长度）
 *   const before = model.pitfalls.items.length;
 *   document.querySelector('[data-sec="pitfalls"] .addrow').click();
 *   ["加一条 +1", () => model.pitfalls.items.length === before + 1];
 *
 * 导出 HTML 烘焙（用运行时动态值，避免断言命中自己）
 *   const js = JSON.stringify(model);
 *   ["烘焙可再解析", () => bakedSrc.includes(js.slice(0, 80))]
 *
 * 异步链路（AI/网络）→ 用 async IIFE 包住整个自检，完成后再调用 finish()
 *   (async () => { ...await generateAI("probe")...; finish(); })();
 */
