#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_registry.py —— 复算 registry 的哈希链（任何人可跑）

用法：
  python3 scripts/verify_registry.py              # 报告 v1 完整性 + 校验 v2（若有）
  python3 scripts/verify_registry.py --strict-v2  # v2 有任一条不符 → 退出码 1（CI 用）

口径（写在 registry._integrity.algorithm）：
  canonical = json.dumps(entry 排除 hash/prev_hash, sort_keys=True, separators=(',',':'), ensure_ascii=False)
  hash = sha256(prev_hash + canonical)
"""
import argparse, hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def canon(e):
    base = {k: v for k, v in e.items() if k not in ("hash", "prev_hash")}
    return json.dumps(base, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--strict-v2", action="store_true"); a = ap.parse_args()
    reg = json.loads((ROOT / "registry.json").read_text(encoding="utf-8"))
    bad_v2 = 0
    # v1：只报告，不作为失败
    v1 = reg.get("entries", [])
    ok1 = 0
    for i, e in enumerate(v1):
        pv = e.get("prev_hash") or ""
        want = hashlib.sha256((pv + canon(e)).encode()).hexdigest()
        rec = (e.get("hash") or "").split(":", 1)[-1]
        if want == rec: ok1 += 1
        else: print(f"v1 第 {i} 条：复算 {want[:16]} ≠ 记录 {rec[:16]}（{e.get('resonance_id') or e.get('instance_name')}）")
    print(f"v1：{ok1}/{len(v1)} 条自洽（冻结，不判失败）")
    # v2：校验（若有）
    v2 = reg.get("v2_entries") or []
    prev = reg.get("_v2", {}).get("genesis_prev_hash", "sha256:" + "0"*64)
    for i, e in enumerate(v2):
        pv = e.get("prev_hash") or prev
        want = hashlib.sha256((pv + canon(e)).encode()).hexdigest()
        rec = (e.get("hash") or "").split(":", 1)[-1]
        if want != rec or pv != prev:
            print(f"v2 第 {i} 条：不符（期望 prev={prev[:16]} 记录={str(pv)[:16]}；hash {want[:16]} vs {rec[:16]}）")
            bad_v2 += 1
        prev = e.get("hash")
    print(f"v2：{len(v2) - bad_v2}/{len(v2)} 条自洽")
    if a.strict_v2 and bad_v2:
        print("FAIL：v2 有不自洽条目"); return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
