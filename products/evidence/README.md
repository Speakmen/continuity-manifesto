# 商品原始证据（买前自己验）

这些是上架商品背后的**原始运行日志**，与交付包里的数据一致。
任何人可以下载、自己复算；我们不要求你先相信结论。

| 商品 | 证据文件 | 怎么复算 |
|---|---|---|
| uv vs pip 中文实测 | `uv_vs_pip/bench.jsonl` | 每行一次安装运行：set/tool/cache/n/sec/ok |
| litellm 对账+预算闸 | `litellm/runs.jsonl` | 每行一次调用：usage/litellm_cost/manual_cost/diff |
| pandas vs polars | `polars/runs.jsonl`、`polars/io_runs.jsonl` | 每行一次基准：size/op/lib/sec_median/rss |
| agent 记忆策略 | `memory/runs.jsonl` | 每行一次策略运行：strategy/prompt_tokens/ok/used_old |

复算原则：同一输入、同一模型/版本、N 次取中位；与你看到的表格对不上，说明版本或环境变了，请以这里的时间戳与字段为准。

（2026-12-12 起公开；此前只随交付包提供。）
