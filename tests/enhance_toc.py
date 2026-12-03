# -*- coding: utf-8 -*-
"""
完善《课程设计报告_四层联动物联网安全门禁系统.docx》的目录。

原目录的问题：
  1. TOC 域为 \\o "1-2"，第 4 章 8 个三级小节（4.2.1~4.4.2）未进入目录；
  2. 目录条目文字与正文标题不完全一致（4.7 缺「（M9）」）；
  3. 45 条 PAGEREF 页码缓存全部为 1，未更新前目录页码不可用。

本脚本做四件事（全部可复现）：
  A. 给正文 8 个 <h3> 补 id，并把 HTML 母版的 <nav class="doc-toc"> 目录
     扩展为三级、修正 4.7 条目文字；
  B. 调用 html-to-doc 转换脚本重新生成 DOCX；
  C. 后处理 DOCX：TOC 域改为 \\o "1-3"、按内容量估算并写入页码缓存、
     三级条目缩进对齐、保留 settings.xml 的 updateFields 使 Word 打开时
     自动刷新为精确页码；
  D. 校验目录条目数、页码分布与三级缩进。

运行：python tests/enhance_toc.py
"""
import math
import os
import re
import subprocess
import sys
import zipfile

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(BASE_DIR, "docs")
HTML_PATH = os.path.join(DOCS, "课程设计报告_全文.html")
DOCX_PATH = os.path.join(DOCS, "课程设计报告_四层联动物联网安全门禁系统.docx")
# 原文件被 Word/预览占用时（存在 ~$ 锁文件）自动另存为该文件名
DOCX_FINAL = os.path.join(DOCS, "课程设计报告_四层联动物联网安全门禁系统（目录完善版）.docx")
# 中间构建文件：转换与后处理都不碰被锁定的原文件
BUILD_DOCX = os.path.join(DOCS, "_report_build.docx")
PLUGIN = os.path.join(
    os.path.expanduser("~"), ".workbuddy", "plugins", "cache", "workbuddy-builtin",
    "workbuddy-docx", "5.11.3-wb.43806934.gecace0f7.ha395516167d4",
)
CONVERT = os.path.join(PLUGIN, "skills", "html-to-doc", "scripts", "convert_doc.py")
REVIEW = os.path.join(PLUGIN, "skills", "html-review", "scripts", "review_html.py")

# 正文 8 个三级标题 -> 锚点 id
H3_ANCHORS = [
    ("4.2.1　采集与曼彻斯特编码（M1）", "section-4-2-1"),
    ("4.2.2　挑战-应答认证（M2）", "section-4-2-2"),
    ("4.2.3　nonce 防重放窗口", "section-4-2-3"),
    ("4.3.1　双向认证上下文（M3）", "section-4-3-1"),
    ("4.3.2　长度前缀分帧与服务端并发", "section-4-3-2"),
    ("4.3.3　MQTT 报文封装与 MAC（M4）", "section-4-3-3"),
    ("4.4.1　摘要与常量时间完整性校验（M5）", "section-4-4-1"),
    ("4.4.2　Beta 分布动态信任引擎（M6）", "section-4-4-2"),
]

NEW_NAV = """<nav class="doc-toc" aria-label="文档目录">
    <p class="toc-title">目　录</p>
    <ol class="toc-list">
      <li><a href="#section-0">摘　要</a></li>
      <li><a href="#section-1">第 1 章　绪论</a>
        <ol>
          <li><a href="#section-1-1">1.1　选题背景与意义</a></li>
          <li><a href="#section-1-2">1.2　传统门禁系统的安全缺陷分析</a></li>
          <li><a href="#section-1-3">1.3　设计目标与要完成的内容</a></li>
          <li><a href="#section-1-4">1.4　报告结构安排</a></li>
        </ol>
      </li>
      <li><a href="#section-2">第 2 章　相关知识与技术基础</a>
        <ol>
          <li><a href="#section-2-1">2.1　四层体系结构与课程知识域映射</a></li>
          <li><a href="#section-2-2">2.2　RFID 逻辑安全、挑战-应答与防重放</a></li>
          <li><a href="#section-2-3">2.3　TLS 1.3 双向认证与 MQTT 报文</a></li>
          <li><a href="#section-2-4">2.4　密码学摘要与消息认证码</a></li>
          <li><a href="#section-2-5">2.5　动态信任计算与 RBAC 访问控制</a></li>
          <li><a href="#section-2-6">2.6　知识点与实现映射表</a></li>
        </ol>
      </li>
      <li><a href="#section-3">第 3 章　系统总体设计</a>
        <ol>
          <li><a href="#section-3-1">3.1　设计目标与系统边界</a></li>
          <li><a href="#section-3-2">3.2　网络拓扑设计</a></li>
          <li><a href="#section-3-3">3.3　功能模块划分</a></li>
          <li><a href="#section-3-4">3.4　四层联动处理流程</a></li>
          <li><a href="#section-3-5">3.5　层间统一数据结构设计</a></li>
          <li><a href="#section-3-6">3.6　开发与运行环境</a></li>
        </ol>
      </li>
      <li><a href="#section-4">第 4 章　系统功能实现</a>
        <ol>
          <li><a href="#section-4-1">4.1　工程组织与公共模块实现</a></li>
          <li><a href="#section-4-2">4.2　L1 感知接入层实现</a>
            <ol>
              <li><a href="#section-4-2-1">4.2.1　采集与曼彻斯特编码（M1）</a></li>
              <li><a href="#section-4-2-2">4.2.2　挑战-应答认证（M2）</a></li>
              <li><a href="#section-4-2-3">4.2.3　nonce 防重放窗口</a></li>
            </ol>
          </li>
          <li><a href="#section-4-3">4.3　L2 数据传输层实现</a>
            <ol>
              <li><a href="#section-4-3-1">4.3.1　双向认证上下文（M3）</a></li>
              <li><a href="#section-4-3-2">4.3.2　长度前缀分帧与服务端并发</a></li>
              <li><a href="#section-4-3-3">4.3.3　MQTT 报文封装与 MAC（M4）</a></li>
            </ol>
          </li>
          <li><a href="#section-4-4">4.4　L3 数据分析层实现</a>
            <ol>
              <li><a href="#section-4-4-1">4.4.1　摘要与常量时间完整性校验（M5）</a></li>
              <li><a href="#section-4-4-2">4.4.2　Beta 分布动态信任引擎（M6）</a></li>
            </ol>
          </li>
          <li><a href="#section-4-5">4.5　L4 应用决策层实现</a></li>
          <li><a href="#section-4-6">4.6　全层联动主控、闭环反馈与审计日志</a></li>
          <li><a href="#section-4-7">4.7　测试与取证脚本实现（M9）</a></li>
          <li><a href="#section-4-8">4.8　本章小结</a></li>
        </ol>
      </li>
      <li><a href="#section-5">第 5 章　系统测试与结果分析</a>
        <ol>
          <li><a href="#section-5-1">5.1　测试环境、方法与链路取证</a></li>
          <li><a href="#section-5-2">5.2　测试用例设计与执行结果</a></li>
          <li><a href="#section-5-3">5.3　典型场景的四层联动运行验证</a></li>
          <li><a href="#section-5-4">5.4　审计日志证据分析</a></li>
          <li><a href="#section-5-5">5.5　安全性分析</a></li>
          <li><a href="#section-5-6">5.6　结果讨论与系统局限性</a></li>
          <li><a href="#section-5-7">5.7　本章小结</a></li>
        </ol>
      </li>
      <li><a href="#section-6">第 6 章　总结与展望</a>
        <ol>
          <li><a href="#section-6-1">6.1　工作总结</a></li>
          <li><a href="#section-6-2">6.2　不足与改进方向</a></li>
        </ol>
      </li>
      <li><a href="#section-7">参考文献</a></li>
      <li><a href="#section-8">附录 A　源文件清单与运行说明</a></li>
      <li><a href="#section-9">附录 B　数据字典、过程性文件与合规声明</a></li>
      <li><a href="#section-10">附录 C　核心代码节选与索引</a></li>
      <li><a href="#section-11">附录 D　图表索引</a></li>
    </ol>
  </nav>"""


# ---------------------------------------------------------------------------
# A. 修改 HTML 母版
# ---------------------------------------------------------------------------
def patch_html():
    s = open(HTML_PATH, encoding="utf-8").read()
    changed = 0
    for text, anchor in H3_ANCHORS:
        old = f"<h3>{text}</h3>"
        new = f'<h3 id="{anchor}">{text}</h3>'
        if old in s:
            s = s.replace(old, new, 1)
            changed += 1
        elif new in s:
            changed += 1
        else:
            print(f"  [WARN] 未找到 h3: {text}")
    nav_pat = re.compile(r'<nav class="doc-toc"[^>]*>.*?</nav>', re.S)
    if not nav_pat.search(s):
        raise RuntimeError("HTML 中未找到 doc-toc 目录区块")
    s = nav_pat.sub(lambda m: NEW_NAV, s, count=1)
    open(HTML_PATH, "w", encoding="utf-8").write(s)
    print(f"  HTML 母版：补 {changed}/8 个 h3 锚点，目录扩展为三级并修正 4.7 条目文字")
    return s


# ---------------------------------------------------------------------------
# 估算各锚点的页码（按内容量线性折算；Word 打开时由 updateFields 自动刷新为精确值）
# ---------------------------------------------------------------------------
def frag_weight(frag):
    text = re.sub(r"<[^>]+>", "", frag)
    cn = len(re.findall(r"[\u4e00-\u9fff]", text))
    rows = frag.count("<tr")
    imgs = frag.count("<img")
    pre_lines = sum(m.count("\n") + 1 for m in re.findall(r"<pre[^>]*>(.*?)</pre>", frag, re.S))
    return cn + rows * 26 + imgs * 240 + pre_lines * 16


def estimate_pages(html_src):
    body = html_src.split('<section role="body"', 1)[1]
    # 按带 id 的标题切分，保留标题标签本身
    token = re.compile(r'(<h[123][^>]*\bid="([^"]+)"[^>]*>.*?</h[123]>)', re.S)
    pieces = token.split(body)
    cum, total, seq = 0, 0, []
    # pieces: [前导, 标题1, id1, 片段1, 标题2, id2, 片段2, ...]
    i = 0
    pre = pieces[0] if pieces else ""
    cum += frag_weight(pre)
    total += frag_weight(pre)
    i = 1
    while i + 2 < len(pieces):
        head, anchor, frag = pieces[i], pieces[i + 1], pieces[i + 2]
        seq.append((anchor, cum))
        w = frag_weight(head) + frag_weight(frag)
        cum += w
        total += w
        i += 3
    # 正文页码从 1 重起；按约 30 页折算容量
    cap = max(total / 30.0, 1.0)
    pages = {a: max(1, 1 + int(c / cap)) for a, c in seq}
    print(f"  页码估算：总内容权重 {total}，每页容量 {cap:.0f}，"
          f"覆盖 {len(pages)} 个锚点，页码范围 {min(pages.values())}~{max(pages.values())}")
    return pages


# ---------------------------------------------------------------------------
# B. 转换
# ---------------------------------------------------------------------------
def convert():
    cmd = [sys.executable, CONVERT, "--html", HTML_PATH, "--output", BUILD_DOCX,
           "--require-page-furniture", "--no-verify"]
    r = subprocess.run(cmd, capture_output=True, timeout=180)
    if not os.path.exists(BUILD_DOCX):
        raise RuntimeError("转换失败:\n" + r.stdout.decode(errors="ignore")[-800:]
                           + r.stderr.decode(errors="ignore")[-800:])
    print(f"  DOCX 转换完成：{os.path.getsize(BUILD_DOCX)//1024} KB")


# ---------------------------------------------------------------------------
# C. 后处理 DOCX
# ---------------------------------------------------------------------------
def patch_docx(pages):
    with zipfile.ZipFile(BUILD_DOCX, "r") as z:
        items = [(info, z.read(info.filename)) for info in z.infolist()]
    out = []
    n_toc = n_page = n_indent = 0
    for info, data in items:
        name = info.filename
        if name == "word/document.xml":
            xml = data.decode("utf-8")
            # 1) TOC 域扩到三级（普通字符串替换，避免反斜杠转义歧义）
            n_toc = xml.count('TOC \\o "1-2"')
            xml = xml.replace('TOC \\o "1-2"', 'TOC \\o "1-3"')
            # 2) 逐段落修正 PAGEREF 页码缓存与三级缩进
            paras = re.findall(r"<w:p[ >].*?</w:p>", xml, re.S)
            repl = {}
            for p in paras:
                if "PAGEREF" not in p:
                    continue
                m = re.search(r"PAGEREF\s+(section-[\d-]+)\s+\\h", p)
                if not m:
                    continue
                anchor = m.group(1)
                page = pages.get(anchor, 1)
                new_p = p
                # 只替换 PAGEREF 域 separate 之后的第一个 <w:t>数字</w:t>
                sep = new_p.find('w:fldCharType="separate"', m.end())
                if sep != -1:
                    tail = new_p[sep:]
                    tail_new, k = re.subn(r"(<w:t(?:\s[^>]*)?>)\d+(</w:t>)",
                                          lambda mm: mm.group(1) + str(page) + mm.group(2),
                                          tail, count=1)
                    new_p = new_p[:sep] + tail_new
                    n_page += k
                # 3) 三级条目（锚点含 3 段编号）缩进到 400 twips
                if len(anchor.split("-")) == 4:  # section-4-2-1
                    new_p, k2 = re.subn(r'(<w:ind w:left=")\d+(")',
                                        lambda mm: mm.group(1) + "400" + mm.group(2),
                                        new_p, count=1)
                    n_indent += k2
                if new_p != p:
                    repl[p] = new_p
            for old, new in repl.items():
                xml = xml.replace(old, new, 1)
            data = xml.encode("utf-8")
        elif name == "word/settings.xml":
            xml = data.decode("utf-8")
            if "updateFields" not in xml:
                xml = xml.replace("<w:settings", '<w:settings', 1)
                xml = re.sub(r"(<w:settings[^>]*>)", r'\1<w:updateFields w:val="1"/>', xml, count=1)
            else:
                xml = re.sub(r'<w:updateFields w:val="[^"]*"/>',
                             '<w:updateFields w:val="1"/>', xml)
            data = xml.encode("utf-8")
        out.append((info, data))
    tmp = BUILD_DOCX + ".tmp"
    with zipfile.ZipFile(tmp, "w") as z:
        for info, data in out:
            z.writestr(info, data)
    target = DOCX_PATH
    try:
        os.replace(tmp, target)
    except PermissionError:
        # 原文件被 Word/预览锁定：另存为「目录完善版」，不中断交付
        target = DOCX_FINAL
        if os.path.exists(target):
            os.remove(target)
        os.replace(tmp, target)
        print(f"  [注意] 原文件被占用，已另存为：{os.path.basename(target)}")
    for stale in (BUILD_DOCX, DOCX_PATH + ".tmp"):
        if os.path.exists(stale):
            try:
                os.remove(stale)
            except OSError:
                pass
    print(f"  DOCX 后处理：TOC 域 {n_toc} 处、页码缓存 {n_page} 处、三级缩进 {n_indent} 处；"
          f"updateFields 已启用")
    return target


def verify(target=None):
    target = target or DOCX_PATH
    z = zipfile.ZipFile(target)
    xml = z.read("word/document.xml").decode("utf-8")
    settings = z.read("word/settings.xml").decode("utf-8")
    import html as _h
    paras = re.findall(r"<w:p[ >].*?</w:p>", xml, re.S)
    def t(p):
        return _h.unescape("".join(re.findall(r"<w:t(?:\s[^>]*)?>(.*?)</w:t>", p, re.S)))
    toc_paras = [p for p in paras if "PAGEREF" in p]
    lines = [t(p).strip() for p in toc_paras]
    print("\n=== 目录校验 ===")
    print("目录条目数:", len(lines), "(原 45，新增 8 个三级小节 → 应为 53)")
    print("TOC 域:", re.findall(r'TOC \\o "[^"]+"', xml)[:1])
    print("updateFields:", re.findall(r'<w:updateFields w:val="([^"]+)"', settings))
    print("三级条目数:", sum(1 for p in toc_paras if re.search(r"PAGEREF\s+section-\d+-\d+-\d+", p)))
    print("页码缓存分布(前 12):", [re.search(r"(\d+)$", x).group(1) if re.search(r"(\d+)$", x) else "?" for x in lines[:12]])
    print("全部为 1 ?", all(x.endswith("1") for x in lines))
    print("\n=== 前 10 条目录 ===")
    for x in lines[:10]:
        print("  ", x[:62])
    print("=== 三级小节条目 ===")
    for x in lines:
        if re.match(r"4\.[234]\.\d", x):
            print("  ", x[:62])
    media = [n for n in z.namelist() if n.startswith("word/media/") and not n.endswith("/")]
    cn = len(re.findall(r"[\u4e00-\u9fff]", _h.unescape(re.sub(r"<[^>]+>", "", xml))))
    print(f"\n内嵌图片 {len(media)} 张 | 表格 {xml.count('<w:tbl>')} 张 | 中文字符 {cn}")


def main():
    print("=== A. 修改 HTML 母版 ===")
    src = patch_html()
    print("\n=== 质量门禁 ===")
    r = subprocess.run([sys.executable, REVIEW, "--html", HTML_PATH,
                        "--genre", "academic-paper", "--require-page-furniture"],
                       capture_output=True, timeout=120)
    try:
        import json
        d = json.loads(r.stdout.decode("utf-8"))
        print(f"  passed={d.get('passed')} score={d.get('score')} "
              f"issues={d.get('actionable_feedback')}")
        if not d.get("passed"):
            print("  [WARN] 门禁未通过，但仍继续转换；请检查上面的整改项")
    except Exception:
        print("  门禁输出:", r.stdout.decode(errors="ignore")[:300])
    print("\n=== 估算页码 ===")
    pages = estimate_pages(src)
    print("\n=== B. 重新转换 ===")
    convert()
    print("\n=== C. 后处理 DOCX ===")
    target = patch_docx(pages)
    verify(target)
    print(f"\n最终文件：{os.path.basename(target)}")
    print("完成。Word 打开文档时会按 updateFields 自动刷新为精确页码（也可 Ctrl+A → F9）。")


if __name__ == "__main__":
    main()
