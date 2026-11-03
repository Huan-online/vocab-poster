/**
 * 打印与导出：让"一个 HTML 文件"变成能交付的成品。
 *
 * 两个功能：
 *   buildPrintNode()  —— 克隆海报、整体缩放到一页 A3 横向，并**按缩放后尺寸占位**
 *   bakeModelIntoHtml() —— 把当前 model 烘焙回文件里的字面量，导出一个"打开即所见"的 HTML
 *
 * 关键坑（详见 references/pitfalls.md #3 #4）：
 *   1) transform:scale() 不改变布局尺寸 → 分页仍按原始高度切 → 外层必须显式设宽高
 *   2) 只有点按钮才填打印区 → 用户按 Ctrl+P 会打出空白页 → 挂 beforeprint
 */

/* ------------------------------------------------------------------ */
/* 打印                                                                */
/* ------------------------------------------------------------------ */

/**
 * @param {HTMLElement} sheet 海报根节点（设计稿宽度固定，如 1580px）
 * @param {object} opts { paperW:1540, paperH:1070, width:1580 }
 * @returns {HTMLElement} 可直接插入 #printArea 的包装节点
 */
function buildPrintNode(sheet, opts) {
  opts = opts || {};
  const designW = opts.width || 1580;
  const paperW = opts.paperW || 1540;   // A3 横向 420mm - 2×6mm 边距 ≈ 1540px @96dpi
  const paperH = opts.paperH || 1070;   // 297mm - 12mm ≈ 1070px
  const h = sheet.offsetHeight || 1;
  const scale = Math.min(1, paperW / designW, paperH / h);

  const outer = document.createElement("div");
  outer.style.width = Math.round(designW * scale) + "px";
  outer.style.height = Math.round(h * scale) + "px";
  outer.style.overflow = "hidden";

  const clone = sheet.cloneNode(true);
  clone.removeAttribute("id");
  clone.style.width = designW + "px";
  clone.style.boxShadow = "none";
  clone.style.transformOrigin = "top left";
  clone.style.transform = `scale(${scale})`;

  outer.appendChild(clone);
  return outer;
}

/** 表单按钮用：先填打印区，再调 print() */
function printSheet(sheet, areaId) {
  const area = document.getElementById(areaId || "printArea");
  area.innerHTML = "";
  area.appendChild(buildPrintNode(sheet));
  setTimeout(() => window.print(), 60);
}

/** 挂上 beforeprint/afterprint —— 让 Ctrl+P 也正常 */
function attachAutoPrint(sheet, areaId) {
  window.addEventListener("beforeprint", () => {
    const area = document.getElementById(areaId || "printArea");
    if (!area.firstChild) area.appendChild(buildPrintNode(sheet));
  });
  window.addEventListener("afterprint", () => {
    const area = document.getElementById(areaId || "printArea");
    area.innerHTML = "";
  });
}

/* ------------------------------------------------------------------ */
/* 导出可独立打开的 HTML                                                */
/* ------------------------------------------------------------------ */

/**
 * 把 model 替换进源码里的 `const EXAMPLE = {...};` 字面量。
 * 前提：源码里那个对象以列 0 的 `};` 结尾（正则 [\s\S]*?\n}; 才能可靠匹配）。
 *
 * @param {object} model  当前数据
 * @param {string} varName 变量名，默认 EXAMPLE
 * @param {string} [html] 源文档字符串，默认取当前 document
 * @returns {string|null} 烘焙后的完整 HTML；匹配失败返回 null
 */
function bakeModelIntoHtml(model, varName, html) {
  const name = varName || "EXAMPLE";
  const src = html || ("<!DOCTYPE html>\n" + document.documentElement.outerHTML);
  const re = new RegExp("const " + name + " = \\{[\\s\\S]*?\\n\\};");
  if (!re.test(src)) return null;
  return src.replace(re, () => "const " + name + " = " + JSON.stringify(model, null, 2) + ";");
}

/** 导出前的清理：把运行时 DOM 清空，避免文件里带一份"脏快照" */
function cleanCloneForExport() {
  const clone = document.documentElement.cloneNode(true);
  ["#sheet", "#printArea", "#log"].forEach((sel) => {
    const el = clone.querySelector(sel);
    if (!el) return;
    if (sel === "#log") { el.textContent = ""; el.style.display = "none"; }
    else el.innerHTML = "";
  });
  return clone;
}

function download(data, name, type) {
  const blob = new Blob([data], { type: type || "application/octet-stream" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1200);
}

if (typeof module !== "undefined") {
  module.exports = { buildPrintNode, printSheet, attachAutoPrint, bakeModelIntoHtml, cleanCloneForExport, download };
}
