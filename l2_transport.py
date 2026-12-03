# -*- coding: utf-8 -*-
"""
L2 数据传输层 —— 网络安全通信协议 (MQTT over TLS / 双向认证)
对应课程知识域④：网络安全通信协议（TLS/DTLS/IPsec/MQTT over TLS）

职责：
  1. 用 Python 标准库 ssl 建立真实 TLS 1.2+ 加密通道；
  2. 双向证书校验（mTLS）：客户端验服务端、服务端验客户端；
  3. 在 TLS 之上模拟 MQTT PUBLISH 主题封装（topic/qos/payload）；
  4. 对载荷附加 HMAC-SHA256 消息认证码，供 L3 校验完整性。
"""
import hashlib
import hmac
import json
import socket
import ssl
import threading

import config
from common import L2Message, CardEvent

TOPIC_PREFIX = "iot/door"


def _tls_server_context() -> ssl.SSLContext:
    """构造服务端 TLS 上下文：加载服务端证书，强制校验客户端证书。"""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(config.SERVER_CERT, config.SERVER_KEY)
    ctx.load_verify_locations(config.CA_CERT)
    ctx.verify_mode = ssl.CERT_REQUIRED   # 双向认证：必须提供客户端证书
    return ctx


def _tls_client_context() -> ssl.SSLContext:
    """构造客户端 TLS 上下文：校验证书链 + 主机名，携带客户端证书。"""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_verify_locations(config.CA_CERT)
    ctx.check_hostname = True
    ctx.load_cert_chain(config.CLIENT_CERT, config.CLIENT_KEY)
    return ctx


def compute_mac(payload: str) -> str:
    """用 HMAC-SHA256 对载荷计算消息认证码（密钥来自 config）。"""
    return hmac.new(config.HMAC_SECRET, payload.encode("utf-8"), hashlib.sha256).hexdigest()


def build_message(event: CardEvent, device_id: str = "door-terminal-01") -> L2Message:
    """把 L1 事件封装成 MQTT PUBLISH 报文，并附加 MAC。"""
    payload = json.dumps(event.__dict__, ensure_ascii=False, sort_keys=True)
    return L2Message(
        topic=f"{TOPIC_PREFIX}/{device_id}/access",
        qos=1,
        payload=payload,
        mac=compute_mac(payload),
    )


def _recv_exact(sock, n: int) -> bytes:
    """从 socket 精确读取 n 字节（TCP 流式协议需循环读取）。"""
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("TLS 连接被对端关闭")
        buf += chunk
    return buf


def send_message(msg: L2Message, host=config.HOST, port=config.PORT):
    """
    客户端：通过 TLS 连接发送一条 L2 报文，并接收服务端回执。
    返回服务端的 JSON 回执字符串。
    """
    raw = json.dumps(msg.__dict__, ensure_ascii=False).encode("utf-8")
    ctx = _tls_client_context()
    with socket.create_connection((host, port), timeout=5) as raw_sock:
        with ctx.wrap_socket(raw_sock, server_hostname="localhost") as tls:
            # 4 字节大端长度前缀 + 报文体，防止粘包
            tls.sendall(len(raw).to_bytes(4, "big") + raw)
            length = int.from_bytes(_recv_exact(tls, 4), "big")
            reply = _recv_exact(tls, length).decode("utf-8")
    return reply


def start_server(handler):
    """
    启动 TLS 服务端，在后台线程持续监听。
    :param handler: 回调函数 handler(msg: L2Message) -> dict，处理 L3/L4 联动逻辑
    :return: (stop_event, thread) 便于主程序优雅关闭
    """
    stop = threading.Event()

    def serve():
        ctx = _tls_server_context()
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind((config.HOST, config.PORT))
            srv.listen(10)
            srv.settimeout(0.5)
            while not stop.is_set():
                try:
                    conn, _ = srv.accept()
                except socket.timeout:
                    continue
                threading.Thread(target=_handle_conn, args=(ctx, conn, handler), daemon=True).start()

    def _handle_conn(ctx, conn, handler):
        try:
            with ctx.wrap_socket(conn, server_side=True) as tls:
                peer_cert = tls.getpeercert()
                cn = _get_cn(peer_cert)
                length = int.from_bytes(_recv_exact(tls, 4), "big")
                msg_dict = json.loads(_recv_exact(tls, length).decode("utf-8"))
                msg = L2Message(**msg_dict)
                # 把 mTLS 校验得到的客户端身份注入报文，体现 L2 身份证据上送 L3/L4
                result = handler(msg, client_cn=cn)
                reply = json.dumps(result, ensure_ascii=False).encode("utf-8")
                tls.sendall(len(reply).to_bytes(4, "big") + reply)
        except (ssl.SSLError, ConnectionError, ValueError) as e:
            # 证书校验失败或报文异常，返回拒绝回执
            try:
                err = json.dumps({"decision": config.DECISION_DENY,
                                  "reason": f"L2 TLS 通道异常: {type(e).__name__}"},
                                 ensure_ascii=False).encode("utf-8")
                conn.sendall(len(err).to_bytes(4, "big") + err)
            except OSError:
                pass
        finally:
            try:
                conn.close()
            except OSError:
                pass

    t = threading.Thread(target=serve, daemon=True)
    t.start()
    return stop, t


def _get_cn(cert: dict) -> str:
    """从证书 subject 中提取 Common Name。"""
    if not cert:
        return ""
    for rdn in cert.get("subject", ()):
        for k, v in rdn:
            if k == "commonName":
                return v
    return ""


if __name__ == "__main__":
    # L2 单独自测：起服务并发送一条测试报文
    def demo_handler(msg, client_cn=""):
        print("服务端收到:", msg.topic, "客户端证书CN:", client_cn)
        return {"decision": "OPEN", "reason": "L2 自测回执"}

    stop, th = start_server(demo_handler)
    import time
    time.sleep(0.3)
    m = build_message(CardEvent("TEST", "abc", 0, "n", True))
    print("客户端收到:", send_message(m))
    stop.set()
