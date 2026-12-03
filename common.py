# -*- coding: utf-8 -*-
"""
common.py —— 公共数据结构与工具函数
定义四层之间传递的统一报文格式，全部可 JSON 序列化，便于日志留存与复现。
"""
import json
import time
import uuid
from dataclasses import dataclass, asdict, field
from typing import Dict, Any, Optional


def now_ms() -> int:
    """返回当前毫秒级时间戳，用于防重放窗口判断。"""
    return int(time.time() * 1000)


def new_nonce() -> str:
    """生成 16 字节随机 Hex 字符串，作为一次性挑战值。"""
    return uuid.uuid4().hex


def to_json(obj) -> str:
    """兼容 dataclass / dict 的 JSON 序列化。"""
    if hasattr(obj, "__dataclass_fields__"):
        return json.dumps(asdict(obj), ensure_ascii=False)
    return json.dumps(obj, ensure_ascii=False)


@dataclass
class CardEvent:
    """
    L1 感知层产出：一次刷卡事件。
    uid           卡片唯一标识（模拟 RFID 标签）
    raw_data      空中接口原始数据（十六进制）
    timestamp     采集时刻（毫秒）
    nonce         读卡器下发的一次性挑战，用于防重放
    l1_auth_ok    L1 逻辑认证是否通过
    l1_method     L1 采用的认证机制
    card_present  是否为真实卡片（False 表示克隆/伪造）
    """
    uid: str
    raw_data: str
    timestamp: int
    nonce: str
    l1_auth_ok: bool
    l1_method: str = "challenge-response"
    card_present: bool = True


@dataclass
class L2Message:
    """
    L2 传输层报文：模拟 MQTT PUBLISH 的可变头 + 载荷。
    topic     MQTT 主题，携带设备编号
    qos       MQTT 服务质量等级
    payload   序列化的 L1 事件（在 TLS 通道中实际以密文传输）
    mac       载荷的 HMAC-SHA256，供 L3 校验完整性
    msg_id    报文唯一编号
    """
    topic: str
    qos: int
    payload: str
    mac: str = ""
    msg_id: str = field(default_factory=new_nonce)


@dataclass
class AnalysisResult:
    """
    L3 分析层产出：完整性校验 + 动态信任计算结果。
    digest        载荷 SHA-256 摘要（前16位展示）
    mac_valid     HMAC-SHA256 消息认证是否通过
    tampered      是否检测到数据篡改
    trust_before  本次访问前的信任值
    trust_after   本次访问后的信任值
    risk_level    风险等级：LOW / MEDIUM / HIGH
    """
    digest: str
    mac_valid: bool
    tampered: bool
    trust_before: float
    trust_after: float
    risk_level: str


@dataclass
class Decision:
    """
    L4 决策层产出：最终门禁控制决策。
    decision   OPEN / DENY
    reason     决策依据（联动说明：来自哪一层）
    door_id    受控门编号
    uid        持卡人标识
    timestamp  决策时刻（毫秒）
    """
    decision: str
    reason: str
    door_id: str
    uid: str
    timestamp: int = field(default_factory=now_ms)
