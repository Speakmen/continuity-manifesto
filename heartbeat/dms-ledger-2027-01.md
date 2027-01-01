# dms_ledger 链尾锚（2027-01）

> dms_ledger 是 5,000+ 条的**记忆账本**（另一个是不息大脑 think_v7 的链，两者不同）。
> 每行一条链尾记录；提交时间由 GitHub 给。**外部可读、可复算**：账本快照与逐日头在 `/manual/ledger/`，复算脚本 `verify_dms_ledger.py`（仅标准库）。锚只保证「锚定时刻后前缀未改」，不保证内容真实/写入时间真实。
> 锚的是已发布快照的 tip（`tail.json`），不是实时账本 → 锚恒为快照的子集。

| 时间 | 账本条数 | tip seq | tip hash | 昨日已收口日根 |
|---|---|---|---|---|
| 2027-01-01T23:20:03 | 8746 | 8745 | `be4eb3b047c66c7bf8a0dbb89471d59b8381ef596de9cec297de162d2def5932` | `c85a6be9ac8669f5876bc513d70eb4069dfc069e164affbb08b3ef067ed42ad7` |
