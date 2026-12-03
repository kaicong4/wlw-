# -*- coding: utf-8 -*-
"""
config.py —— 全局配置
《物联网信息安全技术》课程设计：基于四层联动的物联网安全门禁系统
所有可调参数集中在此，便于测试时修改。
"""
import os

# 项目根目录（基于本文件位置，保证在 PyCharm 任意工作目录下都能运行）
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 证书目录
CERT_DIR = os.path.join(BASE_DIR, "certs")
CA_CERT = os.path.join(CERT_DIR, "ca.crt")
SERVER_CERT = os.path.join(CERT_DIR, "server.crt")
SERVER_KEY = os.path.join(CERT_DIR, "server.key")
CLIENT_CERT = os.path.join(CERT_DIR, "client.crt")
CLIENT_KEY = os.path.join(CERT_DIR, "client.key")

# 数据目录
DATA_DIR = os.path.join(BASE_DIR, "data")
CARD_DB = os.path.join(DATA_DIR, "cards.json")          # 卡片/人员数据库
POLICY_DB = os.path.join(DATA_DIR, "policies.json")     # L4 访问控制策略
TRUST_DB = os.path.join(DATA_DIR, "trust_state.json")   # L3 动态信任状态（运行时生成）

# 日志目录
LOG_DIR = os.path.join(BASE_DIR, "logs")
ACCESS_LOG = os.path.join(LOG_DIR, "access_log.jsonl")   # 门禁审计日志（JSON Lines）

# L2 TLS 监听地址（本机回环，符合"授权实验环境"要求，不对外网开放）
HOST = "127.0.0.1"
PORT = 8883          # MQTT over TLS 标准端口

# L3 动态信任模型参数
TRUST_INITIAL_ALPHA = 2.0     # Beta 分布初始成功计数 (先验)
TRUST_INITIAL_BETA = 2.0      # Beta 分布初始失败计数 (先验)
TRUST_REWARD = 1.0            # 一次合法访问增加的 alpha
TRUST_PENALTY = 3.0           # 一次非法访问增加的 beta（惩罚大于奖励）
TRUST_DECAY = 0.98            # 每次访问前的衰减因子，抑制"躺吃老本"
TRUST_MIN = 0.05              # 信任值下限
TRUST_MAX = 0.95              # 信任值上限
TRUST_THRESHOLD = 0.55        # L4 放行所需的最低信任值

# L3 HMAC 消息认证密钥（课程设计演示用；生产环境应由 KMS 管理）
HMAC_SECRET = b"IoT-Door-Course-Design-HMAC-Key-2026"

# L1 RFID 采集参数
RFID_SAMPLE_BITS = 64         # 模拟卡片 UID 位数

# 决策结果常量
DECISION_OPEN = "OPEN"
DECISION_DENY = "DENY"

# 信任状态持久化开关（关闭则每次运行从初始先验开始，便于测试可复现）
PERSIST_TRUST = False
