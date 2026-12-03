# -*- coding: utf-8 -*-
"""
tls_probe.py —— L2 TLS 通道取证脚本
1. 捕获一次合法连接的 TLS 版本与加密套件（作为报告截图/数据）；
2. 验证"无客户端证书"的连接会被 mTLS 服务端拒绝（双向认证有效性）。
运行: python tests/tls_probe.py
"""
import json
import os
import socket
import ssl
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
import l2_transport as L2
from common import CardEvent

report = {"generated_at": time.strftime("%Y-%m-%d %H:%M:%S")}

# --- 1. 合法双向认证连接，记录协商结果 ---
def handler(msg, client_cn=""):
    report["client_cn_from_cert"] = client_cn
    return {"decision": "OPEN", "reason": "probe"}

stop, _ = L2.start_server(handler)
time.sleep(0.3)

ctx = L2._tls_client_context()
with socket.create_connection((config.HOST, config.PORT), timeout=5) as raw:
    with ctx.wrap_socket(raw, server_hostname="localhost") as tls:
        report["tls_version"] = tls.version()
        cipher = tls.cipher()
        report["cipher_suite"] = cipher[0] if cipher else ""
        report["cipher_bits"] = cipher[2] if cipher else 0
        report["peer_cert_verified"] = bool(tls.getpeercert())
        msg = L2.build_message(CardEvent("A1B2C3D4E5F60003", "abc", 0, "n", True))
        raw_msg = json.dumps(msg.__dict__, ensure_ascii=False).encode()
        tls.sendall(len(raw_msg).to_bytes(4, "big") + raw_msg)
        reply_len = int.from_bytes(L2._recv_exact(tls, 4), "big")  # 先读 4 字节长度前缀
        report["reply"] = L2._recv_exact(tls, reply_len).decode("utf-8")[:120]

# --- 2. 无客户端证书的连接应被拒绝 ---
ctx_no_cert = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
ctx_no_cert.load_verify_locations(config.CA_CERT)
try:
    with socket.create_connection((config.HOST, config.PORT), timeout=5) as raw:
        with ctx_no_cert.wrap_socket(raw, server_hostname="localhost") as tls:
            tls.sendall(b"\x00\x00\x00\x05hello")
            tls.recv(64)
    report["mTLS_no_cert_rejected"] = False
except (ssl.SSLError, ConnectionError, OSError) as e:
    report["mTLS_no_cert_rejected"] = True
    report["reject_reason"] = f"{type(e).__name__}: {str(e)[:80]}"

stop.set()
print(json.dumps(report, ensure_ascii=False, indent=2))
with open(os.path.join(config.LOG_DIR, "tls_probe.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=2)
