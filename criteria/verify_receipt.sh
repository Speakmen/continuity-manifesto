#!/usr/bin/env bash
# verify_receipt.sh —— 离线验证一张判据回执（第三方可跑）
# 用法: ./verify_receipt.sh <pubkey.pem> <签名串> <sig_base64>
set -euo pipefail
PUB="$1"; MSG="$2"; SIG_B64="$3"
TMP=$(mktemp -d)
printf '%s' "$MSG" > "$TMP/msg.txt"
printf '%s' "$SIG_B64" | base64 -d > "$TMP/sig.bin"
echo "签名串: $MSG"
openssl pkeyutl -verify -pubin -inkey "$PUB" -rawin -in "$TMP/msg.txt" -sigfile "$TMP/sig.bin"
rm -rf "$TMP"
