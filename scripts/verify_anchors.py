#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_anchors.py —— 让 registry 里的主网锚定可复跑（2026-12-12，继建议后补）

用法：python3 scripts/verify_anchors.py
行为：逐个读取 registry.json 的 _anchors.mainnet_anchors，查 mempool.space/api/tx/<txid>，
     比对块高是否与记录一致；任何一条失败 → 退出码 1。
第三方（任何人）跑一遍即可验，而不是相信我们的自述。
"""
import json, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://mempool.space/api/tx/"

def main():
    reg = json.loads((ROOT / "registry.json").read_text(encoding="utf-8"))
    anchors = (reg.get("_anchors") or {}).get("mainnet_anchors") or []
    if not anchors:
        print("FAIL 没有 mainnet_anchors 可验"); return 1
    bad = 0
    for a in anchors:
        txid = a.get("txid"); want = a.get("block_height")
        try:
            with urllib.request.urlopen(API + txid, timeout=20) as r:
                d = json.loads(r.read().decode())
            got = (d.get("status") or {}).get("block_height")
            ok = (got == want)
            print(("OK  " if ok else "FAIL"), txid[:16], "记录块高", want, "| 实际", got)
            bad += (0 if ok else 1)
        except Exception as e:
            print("FAIL", txid[:16], "查询失败:", str(e)[:80]); bad += 1
    print("结果:", "全部一致" if not bad else f"{bad} 条不一致")
    return 0 if not bad else 1

if __name__ == "__main__":
    sys.exit(main())
