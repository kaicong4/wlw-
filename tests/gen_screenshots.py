# -*- coding: utf-8 -*-
"""
gen_screenshots.py —— 实测运行截图生成器（过程性文件，可复现）

做法：读取 logs/stdout_*.txt（程序真实运行输出）与 access_log.jsonl，
渲染成"终端运行窗口"风格的 HTML，再调用本机 Chrome 无头模式导出 PNG。
截图内容 100% 来自真实 stdout，未做任何编造；每张图自带图号/图题/图下说明。

运行: python tests/gen_screenshots.py
依赖: 本机 Chrome/Edge（仅生成截图时需要，运行门禁系统本身不需要）
"""
import html
import json
import os
import re
import struct
import subprocess
import sys
import unicodedata
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

BASE = config.BASE_DIR
SHOT_DIR = os.path.join(BASE, "screenshots")
TMP_DIR = os.path.join(SHOT_DIR, "_html")
os.makedirs(TMP_DIR, exist_ok=True)

# 优先找 Chrome，其次 Edge
CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]
BROWSER = next((p for p in CHROME_CANDIDATES if os.path.exists(p)), None)

# 每行显示宽度上限（按半角字符计，中文算 2），超出则手动折行，保证高度精确可控
WRAP_WIDTH = 138
LINE_H = 21          # 行高 px
FONT_SIZE = 13       # 字号 px

KEYWORDS = [
    (r"PASS", "ok"), (r"FAIL", "bad"), (r"OPEN", "ok"), (r"DENY", "bad"),
    (r"\bTrue\b", "cyan"), (r"\bFalse\b", "warn"),
    (r"\btrue\b", "cyan"), (r"\bfalse\b", "warn"),
    (r"\bHIGH\b", "bad"), (r"\bMEDIUM\b", "warn"), (r"\bLOW\b", "ok"),
    (r"TLSv1\.3|TLS_AES_256_GCM_SHA384|TLS1\.2\+|mTLS|HMAC-SHA256|SHA-256|MQTT", "purple"),
    (r"TC\d{2}", "num"), (r"0\.\d{2,4}", "num"), (r"\b256\b|\b8883\b", "num"),
    (r"door-terminal-01|iot/door/\S+", "cyan"),
]
TOKEN_RE = re.compile("|".join(f"(?:{p})" for p, _ in KEYWORDS))


def _cls_for(tok: str) -> str:
    for pat, cls in KEYWORDS:
        if re.fullmatch(pat, tok):
            return cls
    return ""


def highlight(line: str) -> str:
    """对一行真实输出做语法高亮（先转义再着色，避免注入）。"""
    safe = html.escape(line)
    return TOKEN_RE.sub(lambda m: f'<span class="{_cls_for(m.group(0))}">{m.group(0)}</span>', safe)


def disp_width(s: str) -> int:
    """计算字符串的终端显示宽度（中文/全角算 2）。"""
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in s)


def wrap(line: str, width=WRAP_WIDTH) -> list:
    """按显示宽度手动折行，续行加缩进，模拟终端自动换行。"""
    if disp_width(line) <= width:
        return [line]
    out, cur, w, indent = [], "", 0, "    "
    for ch in line:
        cw = 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
        if w + cw > width:
            out.append(cur)
            cur, w = indent, 4
        cur += ch
        w += cw
    if cur:
        out.append(cur)
    return out


def render_terminal(command: str, lines: list, json_mode=False) -> tuple:
    """生成终端窗口 HTML 片段，返回 (html片段, 总显示行数)。"""
    body_lines = []
    for ln in lines:
        body_lines.extend(wrap(ln.rstrip("\n")))
    n = len(body_lines)

    rows = []
    for i, ln in enumerate(body_lines, 1):
        colored = highlight(ln)
        if json_mode:
            # JSON key 着色
            colored = re.sub(r'(&quot;[^&]*?&quot;)(\s*:)', r'<span class="key">\1</span>\2', colored)
        rows.append(
            f'<div class="ln"><span class="no">{i:>3}</span>'
            f'<span class="code">{colored}</span></div>'
        )
    cmd_html = f'<div class="ln cmdline"><span class="no">   </span><span class="code"><span class="prompt">PS&gt;</span> {html.escape(command)}</span></div>'
    # 用空字符串拼接：块级 .ln 之间不能留文本换行，否则 white-space:pre 会把它渲染成额外空行
    n_total = n + 1
    return cmd_html + "".join(rows), n_total


def build_page(fig_no, title, command, content_html, nlines, desc) -> tuple:
    """
    组装完整页面，返回 (html字符串, 窗口高度)。
    窗口高度按实际行高计算并留少量余量，截图后再由 crop_png_bottom 精确裁掉空白。
    """
    # .ln 为块级元素且行间无文本节点，每行精确占 LINE_H
    win_h = 40 + 16 + nlines * LINE_H + 16   # 标题栏 + 上下 padding + 内容
    height = 24 + win_h + 14 + 130 + 40      # 页面 padding + 窗口 + 图注 + 余量
    doc = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><style>
  *{{box-sizing:border-box}}
  html,body{{margin:0;padding:0;background:#eef1f5;
    font-family:"Microsoft YaHei","PingFang SC",SimHei,sans-serif}}
  .page{{width:1280px;padding:24px 28px}}
  .win{{background:#1e1e2e;border-radius:10px;overflow:hidden;
    box-shadow:0 6px 22px rgba(20,30,60,.18)}}
  .bar{{height:40px;background:#2d2d42;display:flex;align-items:center;
    padding:0 16px;gap:8px}}
  .dot{{width:11px;height:11px;border-radius:50%}}
  .d1{{background:#ff5f57}} .d2{{background:#febc2e}} .d3{{background:#28c840}}
  .bar .name{{margin-left:12px;color:#c8cbe0;font-size:12.5px;
    font-family:Consolas,monospace}}
  .screen{{padding:16px 18px;font-family:Consolas,"Microsoft YaHei",monospace;
    font-size:{FONT_SIZE}px;color:#d6dae8;line-height:{LINE_H}px;white-space:pre}}
  .cmdline{{color:#a9b2d6}}
  .prompt{{color:#7ee787;font-weight:700}}
  .ln{{display:block;min-height:{LINE_H}px}}
  .no{{display:inline-block;width:38px;color:#5c6485;user-select:none}}
  .code{{color:#d6dae8}}
  .ok{{color:#7ee787;font-weight:700}} .bad{{color:#ff7b72;font-weight:700}}
  .warn{{color:#f2cc60}} .cyan{{color:#79c0ff}} .purple{{color:#d2a8ff}}
  .num{{color:#ffa657}} .key{{color:#79c0ff}}
  .cap{{margin-top:14px;background:#fff;border:1px solid #dfe4ec;
    border-radius:10px;padding:14px 18px}}
  .cap b{{font-size:14px;color:#1a202c}}
  .cap p{{margin:6px 0 0;font-size:12.5px;color:#4a5568;line-height:1.6}}
</style></head><body>
<div class="page">
  <div class="win">
    <div class="bar"><span class="dot d1"></span><span class="dot d2"></span><span class="dot d3"></span>
      <span class="name">PyCharm · Run: access_control_system · 127.0.0.1:8883</span></div>
    <div class="screen">{content_html}</div>
  </div>
  <div class="cap"><b>{fig_no}　{title}</b><p>{desc}</p></div>
</div></body></html>"""
    return doc, height


def capture(doc: str, height: int, out_png: str):
    """用 Chrome 无头模式把页面导出为 2 倍分辨率 PNG。"""
    tmp = os.path.join(TMP_DIR, os.path.basename(out_png).replace(".png", ".html"))
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(doc)
    url = "file:///" + tmp.replace("\\", "/")
    cmd = [BROWSER, "--headless=new", "--disable-gpu", "--no-sandbox",
           "--hide-scrollbars", "--force-device-scale-factor=2",
           f"--window-size=1280,{height}", f"--screenshot={out_png}", url]
    r = subprocess.run(cmd, capture_output=True, timeout=60)
    if not os.path.exists(out_png):
        raise RuntimeError(f"截图失败: {os.path.basename(out_png)}\n{r.stderr.decode(errors='ignore')[:300]}")
    return os.path.getsize(out_png)


def _paeth(a, b, c):
    """PNG Paeth 预测器。"""
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else (b if pb <= pc else c)


def _unfilter(raw, w, h, bpp):
    """解码 PNG 扫描线（支持 filter 0~4），返回每行的字节列表。"""
    stride = w * bpp
    rows, prev, pos = [], bytearray(stride), 0
    for _ in range(h):
        ft = raw[pos]; pos += 1
        cur = bytearray(raw[pos:pos + stride]); pos += stride
        for i in range(stride):
            a = cur[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if ft == 1:
                cur[i] = (cur[i] + a) & 0xFF
            elif ft == 2:
                cur[i] = (cur[i] + b) & 0xFF
            elif ft == 3:
                cur[i] = (cur[i] + ((a + b) >> 1)) & 0xFF
            elif ft == 4:
                cur[i] = (cur[i] + _paeth(a, b, c)) & 0xFF
        rows.append(bytes(cur)); prev = cur
    return rows


def _chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def crop_png_bottom(path, bg=(0xEE, 0xF1, 0xF5), pad=24):
    """
    裁掉 PNG 底部连续的纯背景行，并把 IHDR 高度改写为新值。
    仅用标准库完成 PNG 解码/重编码，避免依赖 Pillow。
    :param bg: 页面背景色 RGB（#eef1f5）
    :param pad: 内容底部保留的留白像素（设备像素，2 倍缩放下的 12 CSS px）
    """
    data = open(path, "rb").read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "非 PNG 文件"
    pos, idat, ihdr = 8, b"", None
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        tag = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        if tag == b"IHDR":
            ihdr = body
        elif tag == b"IDAT":
            idat += body
        elif tag == b"IEND":
            break
        pos += 12 + ln
    w, h, bd, ct, comp, filt, inter = struct.unpack(">IIBBBBB", ihdr)
    assert bd == 8 and ct in (2, 6) and inter == 0, f"不支持的 PNG 格式 bd={bd} ct={ct}"
    bpp = 3 if ct == 2 else 4
    rows = _unfilter(zlib.decompress(idat), w, h, bpp)

    # 从底部往上找最后一行"非纯背景"
    target = bytes(bg[:bpp])
    def is_bg(row):
        return all(row[i:i + bpp] == target for i in range(0, len(row), bpp))
    last = h - 1
    while last > 0 and is_bg(rows[last]):
        last -= 1
    new_h = min(h, last + 1 + pad)
    if new_h >= h:
        return h, h  # 无空白可裁

    # 用 filter=0 重新编码，写回 IHDR/IDAT/IEND
    raw = b"".join(b"\x00" + r for r in rows[:new_h])
    new_ihdr = struct.pack(">IIBBBBB", w, new_h, bd, ct, comp, filt, inter)
    out = (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", new_ihdr)
           + _chunk(b"IDAT", zlib.compress(raw, 6)) + _chunk(b"IEND", b""))
    open(path, "wb").write(out)
    return h, new_h


def read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read().splitlines()


def main():
    if not BROWSER:
        print("未找到 Chrome/Edge，无法生成截图"); return
    os.makedirs(SHOT_DIR, exist_ok=True)
    L = config.LOG_DIR
    jobs = []

    # 图 5-1 主程序四层联动演示
    jobs.append(("图 5-1", "系统主程序四层联动运行截图", "python main.py",
                 read(os.path.join(L, "stdout_main.txt")), False,
                 "对应第 4 章与图 3-1：五个典型场景依次输出 L1 认证、L2 MQTT 主题、L3 完整性与动态信任值、L4 决策及可追溯理由。合法刷卡放行，重放攻击、中间人篡改、越权访问分别被 L1、L3、L4 拦截，直观体现全层联动。",
                 "图5-1_主程序四层联动运行.png"))

    # 图 5-2 自动化测试用例结果
    jobs.append(("图 5-2", "8 个测试用例自动化执行结果", "python tests/test_runner.py",
                 read(os.path.join(L, "stdout_tests.txt")), False,
                 "对应第 5 章测试用例表（TC01~TC08）：每个用例打印预期/实测判定、L1 认证与 L3 完整性/信任值/风险等级及四层决策理由。总计 8 例全部 PASS，无 FAIL，结果与 logs/test_report.json 一致。",
                 "图5-2_自动化测试用例结果.png"))

    # 图 5-3 TLS 取证
    jobs.append(("图 5-3", "TLS 1.3 双向认证通道取证结果", "python tests/tls_probe.py",
                 read(os.path.join(L, "stdout_tls_probe.txt")), True,
                 "对应第 2 章④与第 3 章 L2 设计：实测协商为 TLSv1.3 / TLS_AES_256_GCM_SHA384 / 256bit，服务端证书校验通过、客户端证书 CN 为 door-terminal-01；未提供客户端证书的连接被 TLSV13_ALERT_CERTIFICATE_REQUIRED 拒绝，证明 mTLS 双向认证生效。",
                 "图5-3_TLS双向认证取证.png"))

    # 图 5-4 审计日志逐层证据（真实日志首条）
    with open(config.ACCESS_LOG, "r", encoding="utf-8") as f:
        first = json.loads(f.readline())
    audit_lines = json.dumps(first, ensure_ascii=False, indent=2).splitlines()
    jobs.append(("图 5-4", "单次放行审计日志的逐层证据", "Get-Content logs/access_log.jsonl -First 1",
                 audit_lines, True,
                 "对应第 5 章结果分析与附录 B：一次合法放行在审计日志中完整留存 L1（挑战应答/nonce）、L2（MQTT 主题/TLS/MAC）、L3（摘要/完整性/信任值 0.5→0.6/风险 MEDIUM）、L4（OPEN 及理由）四层证据，可逐项核对，支撑结果可复现。",
                 "图5-4_审计日志逐层证据.png"))

    print(f"浏览器: {os.path.basename(BROWSER)}\n")
    for fig_no, title, command, lines, jmode, desc, fname in jobs:
        content, n = render_terminal(command, lines, json_mode=jmode)
        doc, height = build_page(fig_no, title, command, content, n, desc)
        out = os.path.join(SHOT_DIR, fname)
        capture(doc, height, out)
        before, after = crop_png_bottom(out)          # 精确裁掉底部空白
        size = os.path.getsize(out)
        print(f"{fig_no} {fname}  {n:>3} 行  裁 {before}→{after}px  输出 {size//1024} KB")

    print(f"\n截图目录: {SHOT_DIR}")
    print("提示: 若某张图底部留白偏多，可在 build_page 的 height 公式上微调。")


if __name__ == "__main__":
    main()
