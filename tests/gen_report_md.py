# -*- coding: utf-8 -*-
"""
从《课程设计报告_全文.html》生成 Markdown 备用稿（纯标准库，零第三方依赖）。

用途：学校若要求把内容粘进指定的 Word 模板，Markdown 版比 docx 更易复制与改写。
HTML 全文仍是排版母版，本脚本只做结构化转写，不改动任何数据与措辞。

运行：python tests/gen_report_md.py
"""
import html as htmlmod
import os
import re

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE_DIR, "docs", "课程设计报告_全文.html")
DST = os.path.join(BASE_DIR, "docs", "课程设计报告_全文.md")


def inline(s: str) -> str:
    """把行内标签转成 Markdown 等价物，并还原 HTML 实体。"""
    s = re.sub(r"<strong>(.*?)</strong>", r"**\1**", s, flags=re.S)
    s = re.sub(r"<em>(.*?)</em>", r"*\1*", s, flags=re.S)
    s = re.sub(r"<br\s*/?>", " ", s)
    s = re.sub(r"<[^>]+>", "", s)
    return htmlmod.unescape(s).strip()


def table_md(inner: str) -> str:
    """把 HTML 表格转成 Markdown 表格。"""
    lines = []
    cap = re.search(r"<caption[^>]*>(.*?)</caption>", inner, re.S)
    if cap:
        lines.append("**" + inline(cap.group(1)) + "**")
        lines.append("")
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", inner, re.S)
    parsed = []
    for r in rows:
        cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r, re.S)
        parsed.append([inline(c).replace("|", "\\|").replace("\n", " ") for c in cells])
    if not parsed:
        return ""
    n = max(len(r) for r in parsed)
    head = parsed[0] + [""] * (n - len(parsed[0]))
    lines.append("| " + " | ".join(head) + " |")
    lines.append("| " + " | ".join(["---"] * n) + " |")
    for r in parsed[1:]:
        r = r + [""] * (n - len(r))
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines)


def main() -> None:
    src = open(SRC, encoding="utf-8").read()
    body = src.split("<body>", 1)[1].split("</body>", 1)[0]
    # 目录由 Word 版 TOC 域承载，Markdown 版不需要静态目录
    body = re.sub(r"<nav\b.*?</nav>", "", body, flags=re.S)
    body = re.sub(r"</?section[^>]*>", "", body)

    out = ["# 基于四层联动的物联网安全门禁系统设计与实现", ""]
    pattern = re.compile(
        r"<(h[1-3]|p|table|pre)(?:\s[^>]*)?>(.*?)</\1>", re.S
    )
    for m in pattern.finditer(body):
        tag, inner = m.group(1), m.group(2)
        raw_open = body[m.start():m.start() + 200]
        if tag in ("h1", "h2", "h3"):
            level = {"h1": "#", "h2": "##", "h3": "###"}[tag]
            out.append(level + " " + inline(inner))
            out.append("")
        elif tag == "pre":
            out.append("```python")
            out.append(htmlmod.unescape(re.sub(r"<[^>]+>", "", inner)).strip("\n"))
            out.append("```")
            out.append("")
        elif tag == "table":
            out.append(table_md(inner))
            out.append("")
        elif tag == "p":
            classes = re.search(r'^<p[^>]*class="([^"]+)"', raw_open)
            cls = classes.group(1) if classes else ""
            img = re.search(r'<img[^>]*src="([^"]+)"[^>]*alt="([^"]*)"', inner)
            if img:
                out.append("![%s](%s)" % (img.group(2), img.group(1)))
                out.append("")
            elif "code-block" in cls:
                out.append("```")
                out.append(htmlmod.unescape(re.sub(r"<[^>]+>", "", inner)).strip("\n"))
                out.append("```")
                out.append("")
            else:
                text = inline(inner)
                if text:
                    if "fig-cap" in cls or "fig-note" in cls:
                        out.append("> " + text)
                    elif "keywords" in cls:
                        out.append("**" + text + "**")
                    else:
                        out.append(text)
                    out.append("")

    with open(DST, "w", encoding="utf-8") as f:
        f.write("\n".join(out).rstrip() + "\n")
    text = "\n".join(out)
    print("已生成:", DST)
    print("中文字符数:", len(re.findall(r"[\u4e00-\u9fff]", text)))
    print("表格数:", text.count("| --- |"))
    print("图片引用数:", len(re.findall(r"!\[", text)))


if __name__ == "__main__":
    main()
