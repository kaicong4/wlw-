# -*- coding: utf-8 -*-
"""
L4 应用决策层 —— 身份认证与访问控制（含 PKI / RBAC）
对应课程知识域⑩：身份认证与访问控制（含 PKI）

职责：
  1. 校验 L2 上送的 mTLS 客户端证书身份（PKI 身份证据）；
  2. 基于 RBAC 策略表按角色判断"门/时段"权限；
  3. 综合 L3 的信任值与完整性结论做出最终 OPEN/DENY 决策，
     并给出可追溯的联动理由（L1/L2/L3/L4 各层依据）。
"""
import json
import time

import config
import repository
from common import Decision


def load_policies() -> dict:
    """从统一数据层读取 L4 RBAC 策略表（远程 MySQL 优先）。"""
    return repository.all_policies()


class AccessController:
    """L4 访问控制决策器。"""

    def __init__(self):
        # 保留实例属性以兼容旧调用；decide() 每次从数据层动态读取，
        # 保证界面里保存用户、权限、有效期后立即生效，无需重启系统。
        self.policies = load_policies()
        self.cards = repository.all_cards()

    @staticmethod
    def _load_cards() -> dict:
        return repository.all_cards()

    @staticmethod
    def _current_hour() -> int:
        return time.localtime().tm_hour

    def decide(self, event: dict, analysis, client_cn: str, door_id: str) -> Decision:
        """
        多因素联动决策。判定顺序（任一不通过即拒绝）：
          L3 完整性 -> L2 证书身份 -> L1 认证结果 -> L4 有效期/注销
          -> L4 RBAC(角色/门/时段，支持卡片级覆盖) -> L3 信任阈值
        卡库与策略每次从统一数据层动态读取，界面保存后立即生效。
        """
        uid = event.get("uid", "UNKNOWN")
        record = repository.card(uid)
        policies = load_policies()
        role = record["role"] if record else "unknown"
        hour = self._current_hour()

        # ① L3 完整性：MAC 校验失败 -> 篡改，拒绝
        if analysis.tampered or not analysis.mac_valid:
            return Decision(config.DECISION_DENY,
                            "L3检测到HMAC校验失败：报文被篡改，拒绝开门", door_id, uid)

        # ② L2 身份：mTLS 客户端证书 CN 必须为授权终端
        if client_cn != "door-terminal-01":
            return Decision(config.DECISION_DENY,
                            f"L2双向认证失败：客户端证书身份({client_cn or '缺失'})未授权", door_id, uid)

        # ③ L1 认证：卡片在场且挑战-应答通过
        if not event.get("l1_auth_ok", False) or not event.get("card_present", False):
            return Decision(config.DECISION_DENY,
                            "L1认证失败：卡片不在场或挑战-应答未通过", door_id, uid)

        # 卡片状态：注销卡直接拒绝
        if record and record["status"] != "active":
            return Decision(config.DECISION_DENY, "卡片已注销/挂失，禁止通行", door_id, uid)

        # ③b 卡片有效期：界面里可为每个用户单独设置生效日与到期日
        if record:
            today = time.strftime("%Y-%m-%d")
            vf = record.get("valid_from") or ""
            vu = record.get("valid_until") or ""
            if vf and today < vf:
                return Decision(config.DECISION_DENY,
                                f"L4授权失败：卡片尚未生效，有效期{vf}至{vu}", door_id, uid)
            if vu and today > vu:
                return Decision(config.DECISION_DENY,
                                f"L4授权失败：卡片已过有效期{vu}", door_id, uid)

        # ④ L4 RBAC：角色是否存在、门权限、时段权限
        policy = policies.get(role)
        if not policy:
            return Decision(config.DECISION_DENY, f"L4授权失败：角色[{role}]无对应策略", door_id, uid)
        # 卡片级权限覆盖，留空则跟随角色策略
        doors = policy["doors"]
        lo, hi = policy["allow_hours"]
        threshold = policy["min_trust"]
        if record:
            if record.get("doors"):
                doors = record["doors"]
            if record.get("hour_start") is not None and record.get("hour_end") is not None:
                lo, hi = record["hour_start"], record["hour_end"]
            if record.get("min_trust") is not None:
                threshold = record["min_trust"]
        if door_id not in doors:
            return Decision(config.DECISION_DENY,
                            f"L4授权失败：角色[{role}]无权进入{door_id}", door_id, uid)
        if not (lo <= hour <= hi):
            return Decision(config.DECISION_DENY,
                            f"L4授权失败：当前{hour}:00不在允许时段[{lo}:00-{hi}:00]", door_id, uid)

        # ⑤ L3->L4 联动：信任值必须达到该角色门槛
        gate = max(threshold, config.TRUST_THRESHOLD)
        if analysis.trust_after < gate:
            return Decision(config.DECISION_DENY,
                            f"L3信任值{analysis.trust_after}低于门槛{gate}，拒绝",
                            door_id, uid)

        reason = (f"四层联动通过：L1卡号{uid}挑战应答成功；L2 mTLS身份{client_cn}可信；"
                  f"L3摘要{analysis.digest}完整且信任值{analysis.trust_after}(风险{analysis.risk_level})；"
                  f"L4角色[{role}]对{door_id}在{hour}:00放行")
        return Decision(config.DECISION_OPEN, reason, door_id, uid)


if __name__ == "__main__":
    ctrl = AccessController()
    print("已加载策略:", list(ctrl.policies.keys()))
