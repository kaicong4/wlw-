# -*- coding: utf-8 -*-
"""
L3 数据分析层 —— 密码学与消息摘要 + 信任管理与动态信任计算
对应课程知识域⑦（密码学与消息摘要）、⑧（信任管理与动态信任计算）

职责：
  1. 对 L2 上送的载荷做 SHA-256 摘要，并用 HMAC-SHA256 校验完整性，识别篡改；
  2. 用 Beta 分布的期望值实现动态信任计算：成功加 alpha、失败加 beta，
     每次访问前先做时间衰减，抑制"一次成功永久可信"；
  3. 输出风险等级，供 L4 决策层使用（体现 L3->L4 的数据联动）。
"""
import hashlib
import hmac
import json
import os

import config
from common import AnalysisResult


class TrustEngine:
    """基于 Beta 分布的动态信任引擎，信任值 = alpha/(alpha+beta)。"""

    def __init__(self, persist=config.PERSIST_TRUST):
        self.persist = persist
        self.state: dict = {}   # uid -> {"alpha": x, "beta": y, "updated": ms}
        if persist and os.path.exists(config.TRUST_DB):
            with open(config.TRUST_DB, "r", encoding="utf-8") as f:
                self.state = json.load(f)

    def _get(self, uid: str) -> dict:
        """取某 uid 的信任状态，不存在则用先验初始化。"""
        if uid not in self.state:
            self.state[uid] = {
                "alpha": config.TRUST_INITIAL_ALPHA,
                "beta": config.TRUST_INITIAL_BETA,
                "updated": 0,
            }
        return self.state[uid]

    def value(self, uid: str) -> float:
        """返回当前信任值（含衰减），范围 [TRUST_MIN, TRUST_MAX]。"""
        st = self._get(uid)
        a, b = st["alpha"] * config.TRUST_DECAY, st["beta"] * config.TRUST_DECAY
        v = a / (a + b)
        return max(config.TRUST_MIN, min(config.TRUST_MAX, v))

    def update(self, uid: str, success: bool):
        """根据本次访问结果更新信任：成功奖励、失败惩罚（惩罚力度更大）。"""
        st = self._get(uid)
        if success:
            st["alpha"] += config.TRUST_REWARD
        else:
            st["beta"] += config.TRUST_PENALTY
        st["updated"] = __import__("time").time()
        if self.persist:
            with open(config.TRUST_DB, "w", encoding="utf-8") as f:
                json.dump(self.state, f, ensure_ascii=False, indent=2)

    def risk_level(self, v: float) -> str:
        """把信任值映射为三档风险等级。"""
        if v >= 0.7:
            return "LOW"
        if v >= 0.45:
            return "MEDIUM"
        return "HIGH"


class Analyzer:
    """L3 分析器：完整性校验 + 动态信任计算。"""

    def __init__(self):
        self.trust = TrustEngine()

    def analyze(self, msg, event: dict) -> AnalysisResult:
        """
        对一条 L2 报文做分析。
        :param msg: L2Message 对象（含 payload 与 mac）
        :param event: 由 payload 解析出的 L1 事件字典
        """
        # --- 完整性校验：重算 HMAC 与报文携带的 MAC 比对 ---
        expected_mac = hmac.new(
            config.HMAC_SECRET, msg.payload.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        mac_valid = hmac.compare_digest(expected_mac, msg.mac or "")
        # SHA-256 摘要（用于日志/取证，取前16位展示）
        digest = hashlib.sha256(msg.payload.encode("utf-8")).hexdigest()[:16]

        uid = event.get("uid", "UNKNOWN")
        before = self.trust.value(uid)

        # 篡改检测：MAC 校验失败即认定载荷被改动，直接判为高风险
        tampered = not mac_valid
        if tampered:
            after = before
            # 篡改属于恶意行为，直接重罚
            self.trust.update(uid, success=False)
            after = self.trust.value(uid)
            level = "HIGH"
        else:
            # 未篡改时，L1 认证结果作为信任更新的依据（L1->L3 联动）
            l1_ok = bool(event.get("l1_auth_ok", False))
            self.trust.update(uid, success=l1_ok)
            after = self.trust.value(uid)
            level = self.trust.risk_level(after)

        return AnalysisResult(
            digest=digest,
            mac_valid=mac_valid,
            tampered=tampered,
            trust_before=round(before, 4),
            trust_after=round(after, 4),
            risk_level=level,
        )


if __name__ == "__main__":
    # L3 单独自测：连续 5 次合法访问观察信任值上升趋势
    an = Analyzer()
    for i in range(5):
        r = an.analyze(
            type("M", (), {"payload": f'{{"uid":"X","i":{i}}}', "mac": ""})(),
            {"uid": "X", "l1_auth_ok": True},
        )
        print(f"第{i+1}次: trust={r.trust_after} level={r.risk_level}")
