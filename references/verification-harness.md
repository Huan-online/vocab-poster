# 用 `#selftest` 证明"它真的能用"

## 为什么不是截图

截图能证明"看起来对"，证明不了：

- 编辑后 `model` 有没有真的变
- 中心节点是不是靠 `translate(-50%)` 蒙对的位置
- 打印会不会被切成两页
- 导出的 HTML 换台浏览器还能不能打开

这些都只有**断言**能证明。做法：页面里留一条 `#selftest` 路由，用无头浏览器跑一遍，把结果写进 `<pre id="log">`，再由脚本读出来。

## 一条命令

```bash
python3 scripts/verify_webapp.py examples/word-poster.html
# → 85 PASS / 0 FAIL，退出码 0
```

脚本做的事：找浏览器（`msedge.exe` / `chrome` / `chromium`）→ 打开 `file://.../app.html#selftest` → `--dump-dom` → 正则取 `<pre id="log">` → `html.unescape` → 统计 PASS/FAIL → 打印并与期望比较。

## 断言清单（示例 85 条，按类分组）

| 类 | 断什么 | 为什么必须有 |
|---|---|---|
| 渲染 | 卡片数 ≥ 8、标题是预期词、列数 = 3 | 防止"点开是空白" |
| 几何 | 中心节点 `offsetLeft === CX`、左右子框边缘对齐、不压枢纽 | 抓 `layout.CX` 这类隐形错位 |
| 布局 | 三列高度差 < 35%、练一练存在 | 抓分栏算法退化 |
| 编辑 | 英文/中文/徽标编辑后 `model` 对应字段变化 | 抓 `data-p` 路径写错 |
| 增删 | 加一条 → 长度 +1；删一条 → 恢复 | 抓事件委托与下标错位 |
| 引擎 | 形态学 10 条（过去式/复数/比较级/不规则）、`extractJSON` 去围栏、`normalizeModel` 兜底 | 抓"看起来对但拼错" |
| AI 链路 | stub `fetch` → 解析成功 + 请求体含 `model`/`response_format` | 无 Key 也能回归 |
| 版面切换 | 切 2 列/4 列后列数正确 | 抓配置不生效 |
| 导出 | JSON 含单词、HTML 锚点可匹配、烘焙后可再解析 | 抓"导出的是旧内容" |
| 打印 | 节点含标题、外层按缩放后尺寸占位、**实测不裁切** | 抓分页与空白页 |

## 两条踩过的假失败

1. **用视觉坐标断言**：`.center` 用 `translate(-50%,-50%)` 居中，`offsetLeft` 是**布局**坐标（=CX 本身），`offsetLeft + width/2` 反而差半个宽度。
   → 断言"居中"就写 `Math.abs(el.offsetLeft - CX) <= 2`。
2. **检测字符串把测试自己也算进去**：写 `!/pitch:50/.test(src)`，而这条断言本身就在 `src` 里，永远失败。
   → 用运行时动态值：`src.includes(JSON.stringify(model).slice(0, 80))`。

## 无头命令矩阵

```bash
# Windows（git-bash）
"/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" --headless=new \
  --virtual-time-budget=8000 --user-data-dir="$LOCALAPPDATA/Temp/shot" \
  --window-size=1400,900 --dump-dom "file:///C:/abs/app.html#selftest"

# macOS
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new \
  --virtual-time-budget=8000 --user-data-dir=/tmp/shot --dump-dom "file://$HOME/app.html#selftest"

# Linux
chromium --headless=new --virtual-time-budget=8000 --user-data-dir=/tmp/shot \
  --dump-dom "file://$HOME/app.html#selftest"
```

- `--virtual-time-budget` 必须给，否则异步断言（图片光栅化、stub 请求）来不及跑
- `--user-data-dir` 给独立目录，避免和用户正在用的浏览器抢 profile 锁
- 路径用 `file:///C:/...` 正斜杠形式；MSYS 的 `/c/...` 只对 bash 内建生效

## CI（GitHub Actions 片段）

```yaml
- uses: actions/checkout@v4
- run: sudo apt-get update && sudo apt-get install -y chromium-browser
- run: python3 scripts/verify_webapp.py examples/word-poster.html
```

`verify_webapp.py` 的退出码就是 CI 结论，不需要额外解析。

## 自检之外的视觉检查

断言管不了"文字压在线上"。每轮改动后：

1. `--screenshot` 出 2x 图（窗口高度要大于设计稿，否则底部会被裁掉而你以为没问题）
2. `vision_analyze` 只问三个问题：**有没有重叠、有没有裁切、有没有错位**
3. 放大局部（`region` 参数）复核最容易出事的地方：最长的那行文字、最窄的那张卡

## 自检代码

见 `templates/selftest-block.js`：复制到页面末尾、把 `#selftest` 加进 URL 即可用。它自带 `PASS/FAIL` 收集、`document.title` 结论（`SELFTEST-ALL-PASS` / `SELFTEST-FAIL`）以及 `fin()`（异步完成后再落盘）。
