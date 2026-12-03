# -*- coding: utf-8 -*-
"""
visual_demo.py —— 四层联动门禁系统「可视化控制台」后端
《物联网信息安全技术》课程设计：基于四层联动的物联网安全门禁系统设计与实现

作用：
  把 L1→L2→L3→L4 的一次真实刷卡过程，用网页逐层展示出来，便于课堂演示与答辩投屏。
  页面上所有字段都来自 main.AccessSystem.swipe() 的真实返回值，前端只做呈现，不造数据。

设计约束（重要）：
  1. 零第三方依赖，仅用 Python 标准库，PyCharm 直接运行；
  2. 不修改 main.py / l1~l4 / config.py / data / tests 的任何逻辑；
  3. 演示产生的刷卡记录写入 logs/visual_demo_log.jsonl，
     不污染课程设计的过程性文件 logs/access_log.jsonl；
  4. 服务只监听 127.0.0.1，TLS 链路仍走 127.0.0.1:8883 的真实 mTLS。

运行:
    python visual_demo.py                # 自动打开浏览器
    python visual_demo.py --port 8081    # 指定网页端口
    python visual_demo.py --no-browser   # 不自动打开（供脚本/截图调用）
"""
import argparse
import json
import os
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import config

# 演示日志独立落盘：避免把演示刷卡混进课程设计的审计日志
DEMO_LOG = os.path.join(config.LOG_DIR, "visual_demo_log.jsonl")
config.ACCESS_LOG = DEMO_LOG

import main as core
import l1_perception as L1
import l3_analysis as L3
import l4_decision as L4

WEB_DIR = os.path.join(BASE_DIR, "web")
INDEX_HTML = os.path.join(WEB_DIR, "index.html")

# 场景直接复用自动化测试用例表，保证网页与报告表 5-2 的 TC01~TC08 一一对应
try:
    from tests.test_runner import CASES as _CASES
except Exception:                                    # 兜底：与 test_runner.py 完全一致
    _CASES = [
        ("TC01", "合法学生 + 授权门 D01 + 正常时段",
         dict(uid="A1B2C3D4E5F60003", door_id="D01"), "OPEN"),
        ("TC02", "管理员 + 授权门 D02",
         dict(uid="A1B2C3D4E5F60001", door_id="D02"), "OPEN"),
        ("TC03", "学生越权访问 D03（RBAC 拒绝）",
         dict(uid="A1B2C3D4E5F60003", door_id="D03"), "DENY"),
        ("TC04", "重放攻击：复用旧 nonce",
         dict(uid="A1B2C3D4E5F60003", door_id="D01", replay=True), "DENY"),
        ("TC05", "中间人篡改载荷：MAC 校验失败",
         dict(uid="A1B2C3D4E5F60002", door_id="D01", tamper=True), "DENY"),
        ("TC06", "已注销卡片",
         dict(uid="A1B2C3D4E5F60099", door_id="D01"), "DENY"),
        ("TC07", "不存在/伪造卡号",
         dict(uid="FFFFFFFFFFFFFFFF", door_id="D01"), "DENY"),
        ("TC08", "卡片未靠近（present=False）",
         dict(uid="A1B2C3D4E5F60003", door_id="D01", present=False), "DENY"),
    ]

_GROUP = {
    "TC01": "正常通行", "TC02": "正常通行",
    "TC03": "异常与越权", "TC04": "攻击场景", "TC05": "攻击场景",
    "TC06": "异常与越权", "TC07": "异常与越权", "TC08": "异常与越权",
}
CASES = [{"id": c[0], "desc": c[1], "kwargs": c[2],
          "expected": c[3], "group": _GROUP.get(c[0], "其他")} for c in _CASES]

_system = None
_lock = threading.Lock()      # 串行化刷卡，保证信任状态与审计日志一致
_seq = 0


# ---------------------------------------------------------------- 数据组装

def _cards_meta():
    """卡库元数据（不暴露 seed 密钥）。"""
    return [{"uid": c["uid"], "owner": c["owner"], "role": c["role"],
             "status": c["status"]} for c in L1.load_cards().values()]


def _policies_meta():
    return [{"role": r, **p} for r, p in L4.load_policies().items()]


def _tls_meta():
    """从真实取证文件读取协商结果，读不到则回退到代码中的确定值。"""
    info = {"version": "TLS 1.2+", "cipher": "由 ssl 标准库协商",
            "mode": "mTLS 双向认证", "client_cn": "door-terminal-01",
            "host": config.HOST, "port": config.PORT}
    p = os.path.join(config.LOG_DIR, "tls_probe.json")
    if os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                d = json.load(f)
            info.update({
                "version": d.get("tls_version", info["version"]),
                "cipher": d.get("cipher_suite", info["cipher"]),
                "bits": d.get("cipher_bits"),
                "client_cn": d.get("client_cn_from_cert", info["client_cn"]),
                "no_cert_rejected": d.get("mTLS_no_cert_rejected"),
            })
        except (OSError, ValueError):
            pass
    return info


def _holder(uid):
    rec = L1.load_cards().get(uid)
    if not rec:
        return "未知持卡人", "unknown"
    return rec["owner"], rec["role"]


def _blocking_layer(reason, decision):
    """根据 L4 给出的真实理由，定位是哪一层把请求拦下来的。"""
    if decision == config.DECISION_OPEN:
        return "L4"
    for key, layer in (("L3检测到", "L3"), ("L2双向", "L2"), ("L2 TLS", "L2"),
                       ("L1认证", "L1"), ("L4授权", "L4"),
                       ("卡片已注销", "L4"), ("L3信任值", "L3")):
        if key in reason:
            return layer
    return "L4"


def _build_view(rec, elapsed_ms, seq, label):
    """把一次真实刷卡的 record 转成前端可直接渲染的结构。"""
    l1, l2, l3, l4 = rec["l1"], rec["l2"], rec["l3"], rec["l4"]
    owner, role = _holder(rec["uid"])
    reason = l4.get("reason") or ""
    decision = l4.get("decision")
    blocked = _blocking_layer(reason, decision)
    trust_after = l3.get("trust_after", 0.0)
    trust_before = l3.get("trust_before", 0.0)
    threshold = config.TRUST_THRESHOLD

    # L3 三种状态：通过 / 信任不足(warn) / 完整性被破坏(block)
    if not l3.get("mac_valid") or l3.get("tampered"):
        l3_state = "block"
    elif trust_after < threshold:
        l3_state = "warn"
    else:
        l3_state = "pass"

    layers = [
        {
            "id": "L1", "name": "感知接入层", "tech": "RFID 采集 · 挑战应答 · 防重放",
            "state": "pass" if l1["auth_ok"] else "block",
            "badge": "认证通过" if l1["auth_ok"] else "认证失败",
            "fields": [
                ["卡片 UID", rec["uid"]], ["持卡人", f"{owner}（{role}）"],
                ["挑战 nonce", str(l1["nonce"]) + "…"],
                ["卡片在场", "是" if l1["present"] else "否"],
                ["认证机制", "HMAC-SHA256 挑战应答"],
            ],
            "raw": l1,
        },
        {
            "id": "L2", "name": "数据传输层", "tech": "MQTT 封装 · HMAC · mTLS 加密",
            "state": "block" if blocked == "L2" else "pass",
            "badge": "通道异常" if blocked == "L2" else "加密送达",
            "fields": [
                ["MQTT 主题", l2["topic"]], ["QoS", str(l2["qos"])],
                ["通道", l2["tls"]], ["客户端证书", "door-terminal-01"],
                ["消息认证码", str(l2["mac"]) + "…"],
            ],
            "raw": l2,
        },
        {
            "id": "L3", "name": "数据分析层", "tech": "SHA-256 摘要 · HMAC 校验 · 动态信任",
            "state": l3_state,
            "badge": {"pass": "完整性正常", "warn": "信任值不足",
                      "block": "检出篡改"}[l3_state],
            "fields": [
                ["SHA-256 摘要", str(l3.get("digest", "")) + "…"],
                ["HMAC 校验", "通过" if l3.get("mac_valid") else "失败"],
                ["篡改标记", "是" if l3.get("tampered") else "否"],
                ["信任值", f"{trust_before} → {trust_after}"],
                ["风险等级", l3.get("risk_level", "-")],
            ],
            "raw": l3,
        },
        {
            "id": "L4", "name": "应用决策层", "tech": "PKI 身份 · RBAC · 信任阈值",
            "state": "pass" if decision == config.DECISION_OPEN else "block",
            "badge": "开门放行" if decision == config.DECISION_OPEN else "拒绝通行",
            "fields": [
                ["受控门", rec["door_id"]], ["最终决策", decision],
                ["角色策略", role], ["放行门槛", str(threshold)],
                ["判定层级", blocked],
            ],
            "raw": l4,
        },
    ]

    return {
        "seq": seq, "label": label, "elapsed_ms": elapsed_ms,
        "uid": rec["uid"], "door_id": rec["door_id"],
        "holder": owner, "role": role,
        "layers": layers,
        "decision": decision, "reason": reason, "blocked_by": blocked,
        "trust": {"before": trust_before, "after": trust_after,
                  "threshold": threshold, "risk": l3.get("risk_level", "-"),
                  "min": config.TRUST_MIN, "max": config.TRUST_MAX},
        "mac_valid": l3.get("mac_valid"), "tampered": l3.get("tampered"),
        "tls": _tls_meta(),
    }


# ---------------------------------------------------------------- 业务入口

def init_system():
    global _system
    os.makedirs(config.LOG_DIR, exist_ok=True)
    # 启动真实的 L2 TLS 服务端 + 装配 L1/L3/L4
    _system = core.AccessSystem()


def resolve_kwargs(body):
    """把前端请求转成 AccessSystem.swipe() 的真实参数。"""
    cid = body.get("case_id")
    if cid:
        for c in CASES:
            if c["id"] == cid:
                return dict(c["kwargs"]), cid
        raise ValueError("未知用例编号: " + str(cid))
    uid = (body.get("uid") or "").strip()
    if not uid:
        raise ValueError("缺少卡片 UID")
    door = (body.get("door_id") or "D01").strip()
    attack = body.get("attack") or "none"
    kw = {"uid": uid, "door_id": door}
    if attack == "replay":
        kw["replay"] = True
    elif attack == "tamper":
        kw["tamper"] = True
    elif attack == "absent":
        kw["present"] = False
    return kw, "自定义"


def run_swipe(body):
    """执行一次真实四层联动刷卡，返回可视化数据。"""
    global _seq
    kw, label = resolve_kwargs(body)
    with _lock:
        t0 = time.perf_counter()
        rec = _system.swipe(**kw)
        elapsed = round((time.perf_counter() - t0) * 1000, 1)
        _seq += 1
        seq = _seq
    return _build_view(rec, elapsed, seq, label)


def reset_session():
    """重置会话：重建 L1 读卡器与 L3 信任引擎，不重启 TLS 服务，稳定且不影响端口。"""
    global _seq
    with _lock:
        _system.reader = L1.RFIDReader()
        _system.analyzer = L3.Analyzer()
        _seq = 0
        # 演示日志一并清空，页面从干净状态重新开始（不触碰 access_log.jsonl）
        try:
            with open(DEMO_LOG, "w", encoding="utf-8"):
                pass
        except OSError:
            pass
    return {"ok": True, "seq": 0}


def recent_logs(limit=12):
    if not os.path.exists(DEMO_LOG):
        return []
    with open(DEMO_LOG, "r", encoding="utf-8") as f:
        lines = f.read().splitlines()
    out = []
    for line in lines[-limit:]:
        try:
            d = json.loads(line)
            out.append({
                "ts": d.get("ts", ""), "uid": d.get("uid", ""),
                "door_id": d.get("door_id", ""),
                "decision": (d.get("l4") or {}).get("decision", ""),
                "trust": (d.get("l3") or {}).get("trust_after"),
                "reason": (d.get("l4") or {}).get("reason", ""),
            })
        except ValueError:
            continue
    return out


# ---------------------------------------------------------------- HTTP 服务

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False))

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            try:
                with open(INDEX_HTML, "rb") as f:
                    self._send(200, f.read(), "text/html; charset=utf-8")
            except OSError:
                self._send(404, "index.html not found", "text/plain; charset=utf-8")
        elif path == "/api/meta":
            self._json({
                "title": "基于四层联动的物联网安全门禁系统",
                "tls": _tls_meta(),
                "cards": _cards_meta(),
                "policies": _policies_meta(),
                "doors": sorted({d for p in _policies_meta() for d in p["doors"]}),
                "cases": CASES,
                "seq": _seq,
                "trust_threshold": config.TRUST_THRESHOLD,
                "demo_log": os.path.basename(DEMO_LOG),
            })
        elif path == "/api/logs":
            self._json({"logs": recent_logs()})
        elif path == "/api/health":
            self._json({"ok": True, "seq": _seq})
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(n) or b"{}")
        except (ValueError, TypeError):
            self._json({"error": "请求体不是合法 JSON"}, 400)
            return
        try:
            if path == "/api/swipe":
                self._json(run_swipe(body))
            elif path == "/api/reset":
                self._json(reset_session())
            else:
                self._json({"error": "not found"}, 404)
        except Exception as e:                       # 把真实异常回给前端，便于排查
            self._json({"error": "%s: %s" % (type(e).__name__, e)}, 500)

    def log_message(self, *args):
        pass                                        # 静默，控制台只留启动信息


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    ap = argparse.ArgumentParser(description="四层联动门禁系统可视化控制台")
    ap.add_argument("--port", type=int, default=8080, help="网页端口，默认 8080")
    ap.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    args = ap.parse_args()

    print("=" * 62)
    print("  四层联动门禁系统 · 可视化控制台")
    print("=" * 62)
    init_system()
    print("  L2 TLS 服务端已就绪  : %s:%d (mTLS 双向认证)" % (config.HOST, config.PORT))
    print("  演示日志（独立文件） : %s" % DEMO_LOG)
    url = "http://127.0.0.1:%d/" % args.port
    srv = Server(("127.0.0.1", args.port), Handler)
    print("  可视化页面           : %s" % url)
    print("  场景用例             : %d 个（与 tests/test_runner.py 一致）" % len(CASES))
    print("  按 Ctrl+C 结束\n")
    if not args.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n正在关闭…")
    finally:
        srv.shutdown()
        _system.close()


if __name__ == "__main__":
    main()
