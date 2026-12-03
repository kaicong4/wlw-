# -*- coding: utf-8 -*-
"""
test_runner.py —— 自动化测试用例与结果记录
覆盖正常开门、越权访问、重放攻击、篡改攻击、注销卡、不存在卡等场景。
运行: python tests/test_runner.py
"""
import json
import os
import sys
import time

# 保证从任意目录运行都能导入上层模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
from main import AccessSystem

# 预期结果表：用例编号 -> (说明, kwargs, 期望决策)
CASES = [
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


def main():
    system = AccessSystem()
    results = []
    passed = 0

    for cid, desc, kwargs, expected in CASES:
        rec = system.swipe(**kwargs)
        actual = rec["l4"]["decision"]
        ok = actual == expected
        passed += int(ok)
        results.append({
            "case_id": cid,
            "description": desc,
            "expected": expected,
            "actual": actual,
            "result": "PASS" if ok else "FAIL",
            "l1_auth": rec["l1"]["auth_ok"],
            "l2_topic": rec["l2"]["topic"],
            "l2_tls": rec["l2"]["tls"],
            "l3_mac_valid": rec["l3"].get("mac_valid"),
            "l3_trust": rec["l3"].get("trust_after"),
            "l3_risk": rec["l3"].get("risk_level"),
            "reason": rec["l4"]["reason"],
        })
        print(f"[{cid}] {desc}")
        print(f"    预期={expected} 实测={actual} -> {'PASS' if ok else 'FAIL'}")
        print(f"    L1认证={rec['l1']['auth_ok']} L3完整性={rec['l3'].get('mac_valid')} "
              f"信任={rec['l3'].get('trust_after')} 风险={rec['l3'].get('risk_level')}")
        print(f"    理由: {rec['l4']['reason']}\n")

    system.close()

    # 写出测试报告 JSON（过程性文件）
    report = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total": len(CASES),
        "passed": passed,
        "failed": len(CASES) - passed,
        "cases": results,
    }
    out = os.path.join(config.LOG_DIR, "test_report.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"总计 {len(CASES)} 例，通过 {passed}，失败 {len(CASES)-passed}")
    print(f"测试报告已写入: {out}")


if __name__ == "__main__":
    main()
