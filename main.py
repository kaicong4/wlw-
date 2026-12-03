# -*- coding: utf-8 -*-
"""
main.py —— 四层联动主程序
《物联网信息安全技术》课程设计：基于四层联动的物联网安全门禁系统设计与实现
L1 感知接入 -> L2 安全传输 -> L3 分析评估 -> L4 授权决策，全层联动闭环。

运行: python main.py
"""
import json
import os
import sys
import time

import config
import l1_perception as L1
import l2_transport as L2
import l3_analysis as L3
import l4_decision as L4
from common import L2Message


class AccessSystem:
    """门禁系统：装配四层组件，提供一次完整刷卡的联动处理入口。"""

    def __init__(self):
        self.reader = L1.RFIDReader()      # L1
        self.analyzer = L3.Analyzer()      # L3
        self.controller = L4.AccessController()  # L4
        # L2 服务端启动：handler 把 L2 报文交给 L3+L4 处理
        self.stop_event, _ = L2.start_server(self._server_handler)
        time.sleep(0.3)  # 等待 TLS 监听就绪

    def _server_handler(self, msg: L2Message, client_cn: str) -> dict:
        """服务端回调：解析载荷 -> L3 分析 -> L4 决策，返回结构化结果。"""
        event = json.loads(msg.payload)
        analysis = self.analyzer.analyze(msg, event)
        decision = self.controller.decide(event, analysis, client_cn,
                                          door_id=event.get("door_id", "D01"))
        return {
            "decision": decision.decision,
            "reason": decision.reason,
            "uid": decision.uid,
            "analysis": analysis.__dict__,
        }

    def swipe(self, uid: str, door_id: str = "D01", present: bool = True,
              replay: bool = False, tamper: bool = False) -> dict:
        """
        一次完整刷卡的四层联动流程。
        :param uid: 卡片 UID
        :param door_id: 目标门
        :param present: 卡片是否真实在场
        :param replay: 是否模拟重放攻击（复用旧 nonce）
        :param tamper: 是否模拟中间人篡改载荷
        :return: 决策与逐层过程记录
        """
        # L1：采集 + 挑战-应答认证
        nonce = "REPLAYNONCE0001" if replay else None
        event = self.reader.sense(uid, nonce=nonce, present=present, allow_replay=replay)
        event.__dict__["door_id"] = door_id

        # L2：封装 MQTT 报文 + HMAC，经 TLS 加密通道发送
        msg = L2.build_message(event)
        if tamper:
            # 模拟中间人篡改：改变 uid 但保留旧 MAC -> L3 必然检出
            d = json.loads(msg.payload)
            d["uid"] = "TAMPERED_UID"
            msg.payload = json.dumps(d, ensure_ascii=False, sort_keys=True)
        reply = json.loads(L2.send_message(msg))

        # 组装逐层证据记录
        record = {
            "uid": uid,
            "door_id": door_id,
            "l1": {"auth_ok": event.l1_auth_ok, "method": event.l1_method,
                   "present": event.card_present, "nonce": event.nonce[:12]},
            "l2": {"topic": msg.topic, "qos": msg.qos,
                   "tls": "TLS1.2+ / mTLS mutual-auth", "mac": msg.mac[:16]},
            "l3": reply.get("analysis", {}),
            "l4": {"decision": reply.get("decision"), "reason": reply.get("reason")},
        }
        self._append_log(record)
        return record

    @staticmethod
    def _append_log(record: dict):
        """审计日志落盘（JSON Lines），并同步写入远程数据库。"""
        os.makedirs(config.LOG_DIR, exist_ok=True)
        with open(config.ACCESS_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.strftime("%Y-%m-%d %H:%M:%S"),
                                **record}, ensure_ascii=False) + "\n")
        try:
            import repository
            src = "demo" if "visual_demo" in os.path.basename(config.ACCESS_LOG) else "course"
            repository.log_access(record, source=src)
        except Exception:
            pass  # 数据库异常不得影响门禁判定本身

    def close(self):
        self.stop_event.set()


def demo():
    """演示：四种典型场景，输出逐层联动结果。"""
    sys_ = AccessSystem()
    scenarios = [
        ("合法学生刷卡进 D01", dict(uid="A1B2C3D4E5F60003", door_id="D01")),
        ("管理员刷卡进 D02", dict(uid="A1B2C3D4E5F60001", door_id="D02")),
        ("重放攻击（复用旧nonce）", dict(uid="A1B2C3D4E5F60003", door_id="D01", replay=True)),
        ("中间人篡改载荷", dict(uid="A1B2C3D4E5F60002", door_id="D01", tamper=True)),
        ("越权访问（学生进D03）", dict(uid="A1B2C3D4E5F60003", door_id="D03")),
    ]
    for title, kwargs in scenarios:
        r = sys_.swipe(**kwargs)
        print(f"\n=== {title} ===")
        print(f"L1 认证: {r['l1']['auth_ok']} | L2 主题: {r['l2']['topic']}")
        print(f"L3 完整性: {r['l3'].get('mac_valid')} 信任值: {r['l3'].get('trust_after')} "
              f"风险: {r['l3'].get('risk_level')}")
        print(f"L4 决策: {r['l4']['decision']} —— {r['l4']['reason']}")
    sys_.close()


if __name__ == "__main__":
    demo()
