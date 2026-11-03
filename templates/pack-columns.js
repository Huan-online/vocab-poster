/**
 * 分栏打包：把卡片放进"当前最矮的一列"。
 *
 * 为什么不用固定行高 / CSS grid：卡片数量与每张高度都由内容决定，
 * 只有"边放边量"才能让三列收敛到接近等高，且不需要预估文字高度。
 *
 * 用法：
 *   const cols = makeColumns(hostEl, 3);
 *   packColumns(cols, cards);           // cards: HTMLElement[]
 *   renumberCards(cols);               // 编号按"先列后行"重排
 *
 * 注意：appendChild 之后立刻读 offsetHeight 会触发布局，这是有意的——
 * 我们要的就是"真实高度"，不是估算值。
 */

/** 建 N 个等高列容器（宽度由 CSS flex 决定） */
function makeColumns(host, n) {
  host.innerHTML = "";
  const cols = [];
  for (let i = 0; i < n; i++) {
    const c = document.createElement("div");
    c.className = "col";
    host.appendChild(c);
    cols.push(c);
  }
  return cols;
}

/**
 * 贪心打包：按给定顺序，把每张卡片塞进当前最矮的列。
 * @param {HTMLElement[]} cols  列容器
 * @param {HTMLElement[]} cards 卡片（顺序 = 阅读顺序）
 * @returns {{cols: HTMLElement[], heights: number[]}}
 */
function packColumns(cols, cards) {
  cards.forEach((card) => {
    let target = cols[0];
    let min = Infinity;
    for (const c of cols) {
      const h = c.offsetHeight; // 强制布局，拿到真实高度
      if (h < min) { min = h; target = c; }
    }
    target.appendChild(card);
  });
  return { cols, heights: cols.map((c) => c.offsetHeight) };
}

/**
 * 分栏后按"先列后行"重新编号：.stitle > .num 里的数字。
 * 跳过 root / 自定义文字徽标（contenteditable 的徽标不动）。
 */
function renumberCards(cols, skipSec) {
  skipSec = skipSec || [];
  let k = 1;
  cols.forEach((col) => {
    Array.from(col.children).forEach((card) => {
      if (skipSec.includes(card.dataset.sec)) return;
      const num = card.querySelector(".stitle > .num");
      if (num && !num.isContentEditable) num.textContent = String(k++);
    });
  });
}

/** 列高差是否可接受（默认 35%），可挂到自检里 */
function columnsBalanced(cols, tol) {
  tol = tol == null ? 0.35 : tol;
  const hs = cols.map((c) => c.offsetHeight);
  const max = Math.max.apply(null, hs);
  const min = Math.min.apply(null, hs);
  return max === 0 || (max - min) < max * tol;
}

if (typeof module !== "undefined") {
  module.exports = { makeColumns, packColumns, renumberCards, columnsBalanced };
}
