# 安装（三种环境，任选一种）

## TRAE（桌面端 / IDE）
```bash
mkdir -p ~/.trae-cn/skills/pre-publish-check
cp SKILL.md ~/.trae-cn/skills/pre-publish-check/
# 重启 TRAE → 插件市场 → 管理 → 技能，数量 +1 即成功
```

## Claude / 兼容 SKILL.md 的 agent
```bash
mkdir -p ~/.claude/skills/pre-publish-check
cp SKILL.md ~/.claude/skills/pre-publish-check/
```

## DSH（DeepSeek Harness）
```bash
mkdir -p ~/.dsh/skills/pre-publish-check
cp SKILL.md ~/.dsh/skills/pre-publish-check/
```

# 填一张 claim 骨架
`CLAIM_TEMPLATE.json` 里每一项都是字段名+说明；填你能填的，没测的删掉。
缺字段=insufficient（数据不足），不是 pass。

# 判一次（任选）
```bash
./check.sh '我的方法比基线好 12%' '{"G1":{"top1_minus_majority":0.12}}'
# 或
curl -s -X POST https://101.133.237.151.sslip.io/ten-gates/check \
  -H 'Content-Type: application/json' \
  -d @CLAIM_TEMPLATE.json
```

# 回执可离线验签
公钥：https://speakmen.github.io/continuity-manifesto/criteria/server-pubkey.pem
方法：https://github.com/Speakmen/continuity-manifesto/blob/main/criteria/VERIFY_RECEIPT.md
