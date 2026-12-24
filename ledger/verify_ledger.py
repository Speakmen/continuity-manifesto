#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_ledger.py —— 外部人独立复算账本链（不依赖我们的机器）

用法（只依赖公网）：
  python3 verify_ledger.py <ledger_all.jsonl> [tail.json] [ledger_forks.json]

规则：
  1) seq 从 1 连续；已登记分叉（ledger_forks.json）按 canonical 豁免一跳
  2) 每条 hash = sha256("{prev}|{seq}|{ts}|{kind}|{ref}|{sha256}")
  3) 首条 prev = GENESIS
  4) 末条 hash 应等于 tail.json 的 tail_hash；行数应等于 full_lines
"""
import hashlib, json, sys


def main():
    if len(sys.argv) < 2:
        print(__doc__); return 2
    rows = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8") if l.strip()]
    tail = json.load(open(sys.argv[2], encoding="utf-8")) if len(sys.argv) > 2 else None
    forks = json.load(open(sys.argv[3], encoding="utf-8")) if len(sys.argv) > 3 else {"forks": []}
    known = {(f.get("seq"), f.get("canonical")) for f in forks.get("forks", [])}

    prev, n_fork = "GENESIS", 0
    for i, r in enumerate(rows):
        if r["seq"] != i + 1 - n_fork:
            if any(s == r["seq"] for s, _ in known):
                n_fork += 1; prev = r["hash"]; continue
            print(f"✗ 第 {i+1} 行：seq 断了（{r['seq']}）"); return 1
        h = hashlib.sha256(f"{prev}|{r['seq']}|{r['ts']}|{r['kind']}|{r['ref']}|{r['sha256']}".encode()).hexdigest()
        if r["prev"] != prev:
            print(f"✗ seq {r['seq']}：prev 对不上"); return 1
        if h != r["hash"]:
            print(f"✗ seq {r['seq']}：自身哈希被改过"); return 1
        prev = h

    print(f"✓ 链完整：{len(rows)} 行｜已登记分叉豁免 {n_fork}｜尾 hash {prev[:16]}…")
    if tail:
        ok_tail = prev == tail.get("tail_hash")
        ok_len = len(rows) == tail.get("full_lines")
        print(f"✓ tail_hash 一致：{ok_tail}｜行数与 tail 一致：{ok_len}")
        if not (ok_tail and ok_len):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
