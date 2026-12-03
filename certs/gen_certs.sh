#!/usr/bin/env bash
# 生成课程设计门禁系统双向 TLS (mTLS) 自签名证书
# 运行方式: bash certs/gen_certs.sh   (需系统已安装 openssl)
set -e

cd "$(dirname "$0")"
DAYS=3650   # 10 年，避免课程设计期间证书过期

echo "[1/5] 生成 CA 私钥与自签名根证书 ..."
openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout ca.key -out ca.crt -days "$DAYS" \
  -subj "/C=CN/ST=Anhui/L=Hefei/O=HFT College/OU=IoT Security/CN=IoT-Door-CA" \
  2>/dev/null

echo "[2/5] 生成服务端私钥与证书请求 (CSR) ..."
openssl req -newkey rsa:2048 -nodes \
  -keyout server.key -out server.csr \
  -subj "/C=CN/ST=Anhui/L=Hefei/O=HFT College/OU=IoT Security/CN=localhost" \
  2>/dev/null

echo "[3/5] 用 CA 签发服务端证书 (含 SAN: localhost / 127.0.0.1) ..."
printf "subjectAltName=DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth\n" > server.ext
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out server.crt -days "$DAYS" -extfile server.ext 2>/dev/null

echo "[4/5] 生成客户端(门禁终端)私钥与证书请求 (CSR) ..."
openssl req -newkey rsa:2048 -nodes \
  -keyout client.key -out client.csr \
  -subj "/C=CN/ST=Anhui/L=Hefei/O=HFT College/OU=IoT Security/CN=door-terminal-01" \
  2>/dev/null

echo "[5/5] 用 CA 签发客户端证书 (extendedKeyUsage=clientAuth) ..."
printf "extendedKeyUsage=clientAuth\n" > client.ext
openssl x509 -req -in client.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out client.crt -days "$DAYS" -extfile client.ext 2>/dev/null

rm -f server.csr client.csr server.ext client.ext ca.srl
echo "证书生成完成: ca.crt / server.crt+key / client.crt+key"
