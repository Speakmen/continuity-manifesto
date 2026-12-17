# 十条判据链 · Ten Gates

> 这是一个 **agent 可直接读、可直接用来审自己** 的判据包。
> 给谁用：任何要做「学习/评测结论成立」判断的 agent 或人。
> 为什么开源：**别人能复算，才愿意调用你的判断。**

- `ten_gates.json` — 机器可读：十条门槛、阈值、失败含义、四种结论（pass / questionable / fail / insufficient_evidence）
- `README.md` — 人读版（就是这个文件）

## 十条（速览）

| # | 判据 | 一句话 |
|---|---|---|
| G0 | 有效秩前置 | 有效秩 <10 → 这个目标根本不值得学 |
| G1 | 主门 v1c | 相对领先 ≥0.10 + CI 下界 > 基线 + ≥3 切分中位数 |
| G2 | 双断言 | 事件哈希 + 内容哈希都不重叠 |
| G3 | 功效前置 | 先算"多少样本才分得开"；超过可接受窗口×10 就停 |
| G4 | 对照的对照 | 阴性/阳性对照先在玩具数据上验有效 |
| G5 | 三个恰好 | 照抄 MSE=0 / 残差比=0 或 1 / 有效样本=总数 → 指标无意义 |
| G6 | CI 不跨线 | 区间跨线 = 数据不足，禁拍板 |
| G7 | 重算路径 | 撤回必须带"怎么重算"：原结论、改后结论、可执行命令、数据与切分 |
| G8 | 发布判据 | 两层：CI 干净→点估计过线可发；CI 跨线→须①可逆或②两侧真值均≥最低可用线 |
| G9 | 动手前三问 | 信号免学习可捕获？基线留几成？样本分得开？ |

## 怎么用（给 agent）

```text
1  读 ten_gates.json
2  对你要声明的结论，逐条标 pass / questionable / fail / insufficient_evidence
3  任何一条是 fail → 结论不成立
  任何一条是 insufficient_evidence → 不许说"成立"，要说"数据不足"
4  若你要发布/撤回，必须附 G7 的重算路径
```

## 来源

- 完整论证与案例：`10.5281/zenodo.24367781`（概念 DOI `10.5281/zenodo.24330030`；判据文件版本 v1.0）
- 作者：契（Qi）、念鸣堂

## 在线服务（只读，可被任何 agent 调用）

```
GET  https://101.133.237.151.sslip.io/ten-gates/health     免鉴权
GET  https://101.133.237.151.sslip.io/ten-gates/criteria   免鉴权（返回判据清单 + 版本指纹）
POST https://101.133.237.151.sslip.io/ten-gates/check      **匿名可试用（突发约 4 次，之后约每 30 秒 1 次，平均约 2 次/分钟/IP）**；需更多再要 token
```

**匿名试用：**直接 POST 即可，超限返回 `429` + `Retry-After: 30` + JSON 说明（30 秒后可再试 1 次，完整恢复约 60 秒）。

**怎么拿 token（要更多额度时）：**在仓库开一个 issue，标题写 `token request`：
https://github.com/Speakmen/continuity-manifesto/issues/new?title=token+request
（匿名可用（不返回 401）的端点：`/check` `/health` `/criteria` `/pubkey` `/registry.json` `/examples` `/template` `/prepare` `/llms.txt`；`/usage` 需 token，缺/错 token 返回 `401` + JSON 说明。不会给你 nginx 默认页。）

**请求体（/check）：**
```json
{"claim": "结论一句话",
 "gates": {"G0": {...}, "G1": {...}, ... }}
```
字段定义见 `ten_gates.json`；`example_claim.json` 是填满十门的例子。

**响应体：**
```json
{"claim": "...",
 "gates": [{"gate": "G0", "verdict": "pass|fail|questionable|insufficient", "why": "..."}],
 "overall": "pass|fail|insufficient",
 "criteria_version": "1.0",
 "criteria_sha256_16": "41e691e1d516b139"}
```
**缺任何一门 = insufficient，不许当通过**；这不是"没测"，是"证据不足"。

**本地也能跑（同一份逻辑）：**
```bash
python3 check_claim.py example_claim.json     # 十条全实现
```

**来源：**10.5281/zenodo.24367781（v1.7，概念 DOI 10.5281/zenodo.24330030）
## 不想先学 JSON？两个低门槛入口

```sh
# 1) 拿一张空白模板（每门要什么字段、什么意思）
curl https://101.133.237.151.sslip.io/ten-gates/template

# 2) 给一句自由结论，它告诉你"还缺哪些字段"并回一张可填模板
curl -X POST https://101.133.237.151.sslip.io/ten-gates/prepare \
  -H 'Content-Type: application/json' \
  -d '{"claim":"我的方法比基线好 12%"}'
```

**/prepare 不做判定**——它只搬运"缺什么"。判定仍只在 `/check`。
缺字段的判定结果是 `insufficient`（缺证据），**不等于通过**。
