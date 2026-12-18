#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""上传前自检：扫一遍仓库（工作区 + git 历史），看有没有密钥、本机路径、私人邮箱等。

用法：
    python3 scripts/scan_privacy.py                 # 工作区 + git 历史
    python3 scripts/scan_privacy.py --no-history    # 只扫工作区

退出码 0 = 干净；1 = 有命中（逐条列出文件、行号、命中片段）。
只依赖标准库。想额外屏蔽自己的名字/昵称，填进下面的 EXTRA_WORDS。
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

EXTRA_WORDS: list[str] = []   # 例如 ["Zhang Wei", "zw123"] —— 你不想出现在仓库里的词

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "__pycache__", ".venv", "node_modules"}
SELF = pathlib.Path(__file__).resolve()
BIN_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".ico", ".zip"}

RULES: list[tuple[str, re.Pattern[str]]] = [
    ("密钥串（sk- / AIza / gh*_ / Bearer / 私钥块）",
     re.compile(r"sk-[A-Za-z0-9_\-]{16,}|AIza[0-9A-Za-z_\-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}"
                r"|xox[baprs]-[A-Za-z0-9\-]{10,}|AKIA[0-9A-Z]{16}|Bearer\s+[A-Za-z0-9._\-]{12,}"
                r"|-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("疑似密钥赋值（排除 <> 占位与空串）",
     re.compile(r"(?i)(?:api[_\-]?key|secret|token|password|passwd)\s*[:=]\s*[\"'][^\"'<>\s]{12,}[\"']")),
    ("本机绝对路径（盘符用户目录 / 用户主目录 / AppData 路径）",
     re.compile(r"[A-Za-z]:\\Users\\|/Users/[A-Za-z]|/home/[A-Za-z]|AppData[/\\]Local")),
    ("非示例邮箱",
     re.compile(r"[\w.+\-]+@(?!example\.(?:com|org)|users\.noreply\.github\.com|github\.com)[\w\-]+\.[A-Za-z]{2,}")),
]


def rules_with_extra() -> list[tuple[str, re.Pattern[str]]]:
    out = list(RULES)
    if EXTRA_WORDS:
        out.append(("自定义词表", re.compile("|".join(re.escape(w) for w in EXTRA_WORDS), re.I)))
    return out


def png_meta_hits(path: pathlib.Path) -> list[str]:
    """PNG 里如果带 tEXt / iTXt / eXIf 元数据就报出来（可能是作者名或本机路径）。"""
    raw = path.read_bytes()
    hits: list[str] = []
    i = 8
    while i + 8 <= len(raw):
        length = int.from_bytes(raw[i:i + 4], "big")
        kind = raw[i + 4:i + 8].decode("latin1")
        if kind in ("tEXt", "iTXt", "zTXt", "eXIf"):
            hits.append(f"{path.relative_to(ROOT)} 含 {kind} 元数据")
        i += 12 + length
    return hits


def scan_text(label: str, text: str, rules) -> list[str]:
    hits: list[str] = []
    for name, pat in rules:
        for m in pat.finditer(text):
            line_no = text.count("\n", 0, m.start()) + 1
            start = text.rfind("\n", 0, m.start()) + 1
            end = text.find("\n", m.end())
            if end == -1:
                end = len(text)
            hits.append(f"[{name}] {label}:{line_no}  «{m.group(0)[:60]}»  {text[start:end].strip()[:120]}")
    return hits


def scan_worktree(rules) -> list[str]:
    hits: list[str] = []
    for path in sorted(ROOT.rglob("*")):
        if path.is_dir() or any(part in SKIP_DIRS for part in path.parts) or path.resolve() == SELF:
            continue
        if path.suffix.lower() in BIN_EXT:
            if path.suffix.lower() == ".png":
                hits += png_meta_hits(path)
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        hits += scan_text("worktree:" + path.relative_to(ROOT).as_posix(), text, rules)
    return hits


def scan_history(rules) -> list[str]:
    try:
        proc = subprocess.run(["git", "-C", str(ROOT), "log", "-p", "--all"],
                              capture_output=True, timeout=120)
    except Exception as exc:  # 没装 git / 不是仓库
        print(f"(跳过 git 历史：{exc})")
        return []
    if proc.returncode != 0:
        print("(跳过 git 历史：不是 git 仓库?)")
        return []
    return scan_text("git-history", proc.stdout.decode("utf-8", errors="ignore"), rules)


def main() -> int:
    with_history = "--no-history" not in sys.argv
    rules = rules_with_extra()
    hits = scan_worktree(rules)
    if with_history:
        hits += scan_history(rules)

    print(f"扫描根目录: {ROOT}")
    print(f"规则 {len(rules)} 条；层: 工作区{'+ git 历史' if with_history else ''}")
    if not hits:
        print("✅ 干净：未发现密钥串、本机路径、私人邮箱、图片元数据")
        return 0
    seen: set[str] = set()
    for h in hits:
        key = h[:200]
        if key in seen:
            continue
        seen.add(key)
        print("  ✗ " + h)
    print(f"❌ 命中 {len(seen)} 处，请处理后再上传")
    return 1


if __name__ == "__main__":
    sys.exit(main())
