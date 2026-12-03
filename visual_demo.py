# -*- coding: utf-8 -*-
"""
visual_demo.py —— 桌面控制台的四层数据装配层
《物联网信息安全技术》课程设计：基于四层联动的物联网安全门禁系统设计与实现

作用：
  把 L1→L2→L3→L4 的一次真实刷卡过程，转换成桌面界面可直接渲染的数据结构。
  desktop_pyside6.py 通过本模块调用 main.AccessSystem.swipe()，界面只做呈现，不造数据。
  本模块是桌面主程序的运行时依赖，不是独立演示程序。

设计约束：
  1. 仅用 Python 标准库 + 项目内模块；
  2. 演示刷卡记录写入 logs/visual_demo_log.jsonl，不污染课程审计日志；
  3. L2 链路仍走 127.0.0.1:8883 的真实 mTLS 双向认证。
"""
import json
import os
import sys
import threading
import time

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

# 场景表：TC01~TC08，与课程设计测试用例一一对应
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


# ---------------------------------------------------------------- 元数据

def _cards_meta():
    """卡库元数据（不暴露 seed 密钥）。"""
    return [{"uid": c["uid"], "owner": c["owner"], "role": c["role"],
             "status": c["status"]} for c in L1.load_cards().values()]


def _policies_meta():
    return [{"role": r, **p} for r, p in L4.load_policies().items()]


def _tls_meta():
    """TLS 协商结果：默认用课程实测值，若存在取证文件则以其为准。"""
    info = {"version": "TLSv1.3", "cipher": "TLS_AES_256_GCM_SHA384",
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
                       ("卡片已注销", "L4"), ("L3信任值", "L3"),
                       ("有效期", "L4")):
        if key in reason:
            return layer
    return "L4"


def _build_view(rec, elapsed_ms, seq, label):
    """把一次真实刷卡的 record 转成界面可直接渲染的结构。"""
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
                ["卡片 UID", rec["uid"]], ["持卡人", "%s（%s）" % (owner, role)],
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
                ["信任值", "%s → %s" % (trust_before, trust_after)],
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
    """启动真实 L2 TLS 服务端并装配 L1/L3/L4。"""
    global _system
    os.makedirs(config.LOG_DIR, exist_ok=True)
    _system = core.AccessSystem()


def resolve_kwargs(body):
    """把界面请求转成 AccessSystem.swipe() 的真实参数。"""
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
    """重置会话：重建 L1 读卡器与 L3 信任引擎，不重启 TLS 服务。"""
    global _seq
    with _lock:
        _system.reader = L1.RFIDReader()
        _system.analyzer = L3.Analyzer()
        _seq = 0
        try:
            with open(DEMO_LOG, "w", encoding="utf-8"):
                pass
        except OSError:
            pass
    return {"ok": True, "seq": 0}
