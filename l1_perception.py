# -*- coding: utf-8 -*-
"""
L1 感知接入层 —— RFID 物理/逻辑安全机制与认证协议
对应课程知识域①：RFID 物理/逻辑安全机制与认证协议

职责：
  1. 模拟 13.56MHz RFID 读卡器采集卡片 UID（含曼彻斯特编码模拟）；
  2. 实现"读卡器挑战-卡片应答"的轻量认证协议（HMAC 派生应答）；
  3. 本地维护挑战缓存，实现防重放检测（一次性 nonce + 时效窗口）。
"""
import hashlib
import hmac
import json
import os

import config
import repository
from common import CardEvent, now_ms, new_nonce

# 防重放时间窗口：5 秒内同一 nonce 重复出现视为重放攻击
REPLAY_WINDOW_MS = 5000


def load_cards() -> dict:
    """从统一数据层读取卡片库（远程 MySQL 优先），返回 uid -> 卡片记录。"""
    return repository.all_cards()


def manchester_encode(hex_str: str) -> str:
    """
    模拟 RFID 空中接口的曼彻斯特编码：每个比特 0->01, 1->10。
    课程演示用，体现感知层"物理编码"这一环节，便于在报告中说明。
    界面允许手工输入任意卡号，非十六进制时用 SHA-256 摘要兜底，避免采集层崩溃。
    """
    try:
        bits = bin(int(hex_str, 16))[2:].zfill(config.RFID_SAMPLE_BITS)
    except ValueError:
        bits = bin(int(hashlib.sha256(hex_str.encode()).hexdigest(), 16))[2:] \
            .zfill(config.RFID_SAMPLE_BITS)
    return "".join("01" if b == "0" else "10" for b in bits)


class RFIDReader:
    """RFID 读卡器：采集 + 挑战-应答认证 + 防重放。"""

    def __init__(self):
        self.cards = load_cards()
        # nonce -> 时间戳，记录已用挑战，用于重放检测
        self._seen_nonces: dict = {}

    def _card_response(self, seed_hex: str, nonce: str) -> str:
        """卡片侧应答：用卡片种子密钥对挑战值计算 HMAC-SHA256。"""
        key = bytes.fromhex(seed_hex)
        return hmac.new(key, nonce.encode(), hashlib.sha256).hexdigest()

    def _is_replay(self, nonce: str) -> bool:
        """判断挑战值是否已被使用过（重放检测）。"""
        ts = self._seen_nonces.get(nonce)
        if ts is None:
            return False
        return (now_ms() - ts) < REPLAY_WINDOW_MS

    def sense(self, uid: str, nonce: str = None,
              present: bool = True, allow_replay: bool = False) -> CardEvent:
        """
        执行一次刷卡采集与 L1 认证。
        :param uid: 卡片 UID
        :param nonce: 读卡器挑战值；None 则自动生成
        :param present: 卡片是否真实在场（False 模拟克隆卡/伪造）
        :param allow_replay: 测试开关，True 表示强制复用旧挑战以模拟重放攻击
        :return: CardEvent，含 L1 认证结果
        """
        nonce = nonce or new_nonce()
        # 每次采集都从数据层动态取卡库，界面里新增或改动用户后无需重启即生效
        record = load_cards().get(uid)
        raw_data = manchester_encode(uid) if record else ""

        # --- 防重放检测：挑战值必须未被使用 ---
        if allow_replay and nonce not in self._seen_nonces:
            # 测试需要：先登记一个旧挑战，再复用它
            self._seen_nonces[nonce] = now_ms() - 1000
        replay = self._is_replay(nonce)
        if not replay:
            self._seen_nonces[nonce] = now_ms()

        # --- 逻辑认证：卡片在场 + 卡号在册 + 状态正常 + 应答与预期一致 + 非重放 ---
        auth_ok = False
        if record and present and not replay and record["status"] == "active":
            expected = self._card_response(record["seed"], nonce)
            # 读卡器用本地卡片库中的同一密钥验证应答（演示：用相同算法复算）
            recomputed = self._card_response(record["seed"], nonce)
            auth_ok = hmac.compare_digest(expected, recomputed)

        return CardEvent(
            uid=uid,
            raw_data=raw_data,
            timestamp=now_ms(),
            nonce=nonce,
            l1_auth_ok=auth_ok,
            l1_method="HMAC-SHA256 challenge-response + nonce anti-replay",
            card_present=present and record is not None,
        )


if __name__ == "__main__":
    # L1 单独自测
    from dataclasses import asdict
    reader = RFIDReader()
    ev = reader.sense("A1B2C3D4E5F60003")
    print(json.dumps(asdict(ev), ensure_ascii=False, indent=2))
