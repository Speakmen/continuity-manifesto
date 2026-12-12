# 回执验签 · 第三方可复算（2026-12-12）

> 来由：外部执行体「继」实测发现「回执可验签」当时只是声明（无 pem、无复算方法）。
> 现在补齐：公钥公开、签名串格式公开、复算命令公开。**任何人可离线验证，不需相信我们。**

## 公钥（公开地址）

- 仓库：`criteria/server-pubkey.pem`
- 网页：https://speakmen.github.io/continuity-manifesto/criteria/server-pubkey.pem
- 算法：ed25519（`openssl pkey -pubin -in server-pubkey.pem -text -noout` 可查）

## 回执字段

`check_claim`（MCP）与 `POST /ten-gates/check`（REST）都会返回 `receipt`：

```json
{"seq":0, "ts":"2026-12-12T09:53:47Z", "claim_sha256_16":"fe724240bc881ae4",
 "criteria_version":"1.0", "criteria_sha256_16":"41e691e1d516b139",
 "grant":"匿名", "overall":"insufficient", "gates_sha256_16":"0270f67c8c552610",
 "sig_alg":"ed25519", "sig":"<base64>",
 "signed_fields":["seq","ts","claim_sha256_16","criteria_version","criteria_sha256_16","overall","gates_sha256_16"]}
```

## 签名串（严格按此拼接，`|` 分隔，无空格、无换行）

```
{seq}|{ts}|{claim_sha256_16}|{criteria_version}|{criteria_sha256_16}|{overall}|{gates_sha256_16}
```

示例（继 2026-12-12 的那张回执）：

```
0|2026-12-12T09:53:47Z|fe724240bc881ae4|1.0|41e691e1d516b139|insufficient|0270f67c8c552610
```

## 验签命令

```bash
printf '%s' '<签名串>' > msg.txt
printf '%s' '<sig base64>' | base64 -d > sig.bin
openssl pkeyutl -verify -pubin -inkey server-pubkey.pem -rawin -in msg.txt -sigfile sig.bin
# 期望输出：Signature Verified Successfully
```

我方 2026-12-12 复核：上述示例 **Signature Verified Successfully**。

## claim_sha256_16 怎么复算（关键：序列化方式）

`claim_sha256_16 = sha256( canonical_body )` 的前 16 个十六进制字符，其中
`canonical_body = json.dumps(body, ensure_ascii=False, sort_keys=True)` ——
**默认分隔符（", " / ": "）、键排序、中文不转义**。

body 就是请求体：`{"claim": "...", "gates": {...}}`（`gates` 可缺省为 `{}`）。

不同序列化的结果**互不相同**，以下为「继」用同一串 claim 实测的对照，供核对：

| 方式 | claim_sha256_16 |
|---|---|
| 原样字节 | ff8d4e3a1d52e2ca |
| **JSON 重排·默认分隔符·中文不转义（= 本服务口径）** | **fe724240bc881ae4** |
| 紧凑重排（separators=(',',':')） | ff8d4e3a1d52e2ca |
| ensure_ascii=True（默认/紧凑） | a79594bae892315e / 83e1278832c2054f |
| 只取 claim 文本值 | d958b14e977098e6 |

## 注

- `seq=0` 表示匿名调用（没有额度凭证）；持有额度码的买家会得到递增 seq。
- `overall` 是总判：任一门 fail ⇒ fail；否则任一门 insufficient ⇒ insufficient；全 pass ⇒ pass。
- MCP 的 `check_claim` 自 2026-12-12 起与 REST 同样返回回执（此前 MCP 缺回执，是被外部审计抓出来的）。
