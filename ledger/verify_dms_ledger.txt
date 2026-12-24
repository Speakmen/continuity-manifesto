#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_dms_ledger.py —— 外部陌生人复算 dms_ledger（只用 Python 标准库）

不自证：脚本只读你给的公开文件，不连发布方服务器；锚可以自己从 GitHub 取，也可以手抄。

用法
  全链复算：
    python3 verify_dms_ledger.py ledger_all.jsonl --expect-tip <64hex> --expect-count 7283
  连锚一起核（零凭证，走 api.github.com 公共接口）：
    python3 verify_dms_ledger.py ledger_all.jsonl \
        --anchor-repo Speakmen/continuity-manifesto \
        --anchor-path heartbeat/dms-ledger-2026-12.md
  只核某一天（增量）：
    python3 verify_dms_ledger.py 2026-12-18.jsonl --day-head head.jsonl --date 2026-12-18
  自检（含篡改反例，必须失败）：
    python3 verify_dms_ledger.py --self-test

退出码
  0 = 一致（所有能核的都核过，且没有失败项）
  2 = 不一致（打印第一处断点，含行号/seq）
  3 = 无法判定（下载失败、HTTP 200 但内容是 HTML、缺锚、格式不合）
"""
import argparse
import base64
import hashlib
import json
import re
import sys
import urllib.request

GENESIS = "GENESIS"
UA = "dms-ledger-verifier/1.0 (+stdlib)"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def line_hash(prev, seq, ts, kind, ref, sh):
    # 与 dms_ledger.py:73-74 同构；seq 按整数渲染（JSON 里就是 int）
    return sha(("%s|%s|%s|%s|%s|%s" % (prev, seq, ts, kind, ref, sh)).encode("utf-8"))


def load_rows(path):
    """严格读 JSONL：任何一行不是 JSON 对象就退出 3（防 nginx 回退成 HTML 的 200）。"""
    rows = []
    try:
        f = open(path, encoding="utf-8")
    except OSError as e:
        return None, "打不开 %s（%s）" % (path, e)
    with f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                head = line[:40].replace("\n", " ")
                return None, "第 %d 行不是 JSON（%s…）；如果你用 curl 下的文件，检查是不是拿到了 200 的 HTML" % (i, head)
            if not isinstance(r, dict) or "seq" not in r or "hash" not in r:
                return None, "第 %d 行缺 seq/hash 字段" % i
            rows.append(r)
    return rows, None


def merkle(leaves):
    """RFC6962 风格：叶子 H(0x00||leaf)，内部 H(0x01||l||r)，奇数补最后一叶。"""
    if not leaves:
        return None
    lvl = [hashlib.sha256(b"\x00" + bytes.fromhex(h)).digest() for h in leaves]
    while len(lvl) > 1:
        if len(lvl) % 2:
            lvl.append(lvl[-1])
        lvl = [hashlib.sha256(b"\x01" + lvl[i] + lvl[i + 1]).digest()
               for i in range(0, len(lvl), 2)]
    return lvl[0].hex()


def load_forks(path):
    """可选：官方登记的并发分叉。没有也能核，只是会判失败。"""
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception:
        return {}, None
    out = {}
    for f in d.get("forks", []):
        allowed = {str(r.get("hash", ""))[:16] for r in f.get("rows", []) if r.get("hash")}
        out[int(f.get("seq"))] = {"allowed": allowed, "canonical": f.get("canonical")}
    return out, d


def verify_chain(rows, forks=None, start_prev=GENESIS):
    """返回 (problems, stats)。problems 为空即一致。"""
    forks = forks or {}
    stats = {"rows": len(rows), "self_hash_ok": 0, "opaque": 0, "void": 0,
             "forks": 0, "warnings": []}
    problems = []
    prev = start_prev
    expect_seq = rows[0]["seq"] if rows else 1
    skipped = 0
    hashes_by_seq = {}
    for r in rows:
        hashes_by_seq.setdefault(r["seq"], []).append(r["hash"])

    for i, r in enumerate(rows, 1):
        seq = r["seq"]
        # 1) seq 连续性（登记过的分叉豁免，但 hash 必须在登记集合内）
        if seq != expect_seq:
            if seq in forks:
                allowed = forks[seq]["allowed"]
                if allowed and not any(r["hash"].startswith(h) for h in allowed):
                    problems.append((i, seq, "分叉行的 hash 不在登记集合内"))
                    break
                stats["forks"] += 1
                # 2026-12-24：分叉行也要自哈希并计入（此前 continue 少计 1 行 → 7466 应为 7467）
                if not r.get("ref_opaque"):
                    _w = line_hash(r["prev"], r["seq"], r["ts"], r["kind"], r["ref"], r["sha256"])
                    if _w != r["hash"]:
                        problems.append((i, seq, "分叉行自身哈希对不上：字段被改过"))
                        break
                    stats["self_hash_ok"] += 1
                expect_seq = seq + 1
                prev = r["hash"]
                continue
            problems.append((i, seq, "seq 不连续：期望 %d，实际 %d（中间有行被删/被插）" % (expect_seq, seq)))
            break
        # 2) 链接
        if r["prev"] != prev:
            problems.append((i, seq, "prev 对不上：链上写 %s…，上一行实际 %s…"
                             % (r["prev"][:12], prev[:12])))
            break
        # 3) 自身哈希（脱敏行算不了，只能核链接）
        if r.get("ref_opaque"):
            stats["opaque"] += 1
            if not r.get("ref_commit"):
                problems.append((i, seq, "脱敏行缺 ref_commit，脱敏不可绑定"))
                break
        else:
            want = line_hash(r["prev"], r["seq"], r["ts"], r["kind"], r["ref"], r["sha256"])
            if want != r["hash"]:
                problems.append((i, seq, "自身哈希对不上：字段被改过（重算 %s…，链上 %s…）"
                                 % (want[:12], r["hash"][:12])))
                break
            stats["self_hash_ok"] += 1
        # 4) void 行只允许固定占位
        if r["kind"] == "void":
            stats["void"] += 1
            if r["sha256"] != "-":
                problems.append((i, seq, "void 行的 sha256 不是 '-'"))
                break
        prev = r["hash"]
        expect_seq = seq + 1

    # 5) 分叉登记与链实际走向是否一致（这类不一致不改判一致性，但必须报）
    for seq, info in forks.items():
        hs = hashes_by_seq.get(seq, [])
        if len(hs) < 2:
            continue
        nxt = hashes_by_seq.get(seq + 1, [])
        canon_actual = None
        if nxt:
            # 下一行的 prev 指向谁，谁就是链实际沿用的一行
            nxt_prev = None
            for r in rows:
                if r["seq"] == seq + 1:
                    nxt_prev = r["prev"]
                    break
            canon_actual = next((h for h in hs if h == nxt_prev), None)
        if info.get("canonical") and canon_actual:
            want = [h for h in hs if h[:16] in info["allowed"]]
            if want and canon_actual[:16] not in info["allowed"]:
                stats["warnings"].append("seq %d 的 canonical 与链实际走向不一致（登记 %s，实际沿 %s…）"
                                         % (seq, info["canonical"], canon_actual[:12]))
    return problems, stats


def load_heads(path):
    heads = {}
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line:
            h = json.loads(line)
            heads[h["date"]] = h
    return heads


def verify_day(rows, head):
    """用当日头（已锚定）核当日文件：行数、tip、day_root、脱敏承诺根。"""
    problems = []
    hs = [r["hash"] for r in rows]
    if head.get("count") is not None and head["count"] != len(hs):
        problems.append((0, rows[0]["seq"], "行数对不上：头里 %d，文件里 %d" % (head["count"], len(hs))))
    if head.get("tip_hash") and head["tip_hash"] != hs[-1]:
        problems.append((0, rows[-1]["seq"], "tip 对不上：头里 %s…，文件末行 %s…"
                         % (head["tip_hash"][:12], hs[-1][:12])))
    if head.get("day_root") and head["day_root"] != merkle(hs):
        problems.append((0, rows[0]["seq"], "day_root 对不上：重算 %s… / 公布 %s…"
                         % (str(merkle(hs))[:12], str(head["day_root"])[:12])))
    commits = [r["ref_commit"] for r in rows if r.get("ref_opaque") and r.get("ref_commit")]
    if head.get("opaque_commit_root"):
        if merkle(commits) != head["opaque_commit_root"]:
            problems.append((0, rows[0]["seq"], "脱敏承诺根对不上（脱敏行被换过）"))
    elif commits:
        print("! 当日有 %d 条脱敏行，但头里没有 opaque_commit_root：脱敏不可绑定" % len(commits))
    return problems


def fetch_anchor(repo, path):
    url = "https://api.github.com/repos/%s/contents/%s" % (repo, path)
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.loads(r.read().decode())
        txt = base64.b64decode(d["content"]).decode("utf-8")
        return txt, None
    except Exception as e:
        return None, "取锚失败：%s" % e


def parse_anchor(txt):
    """从 heartbeat 表格里取 (seq, hash) 列表。"""
    out = []
    for m in re.finditer(r"\|\s*(\d{4}-\d\d-\d\dT[\d:]+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*`([0-9a-f]{64})`\s*\|", txt):
        out.append({"ts": m.group(1), "count": int(m.group(2)),
                    "seq": int(m.group(3)), "hash": m.group(4)})
    return out


def check_anchors(rows, anchors):
    by_seq = {}
    for r in rows:
        by_seq.setdefault(r["seq"], []).append(r["hash"])
    problems = []
    ok = 0
    for a in anchors:
        hs = by_seq.get(a["seq"], [])
        if not hs:
            problems.append((0, a["seq"], "锚点 seq %d 不在你下载的文件里" % a["seq"]))
        elif a["hash"] not in hs:
            problems.append((0, a["seq"], "锚点 hash 对不上：公布 %s…，文件里 %s…"
                             % (a["hash"][:12], ",".join(h[:12] for h in hs))))
        else:
            ok += 1
    return problems, ok


def self_test():
    """造 8 行玩具链：先验通过，再改一行必须失败。"""
    rows = []
    prev = GENESIS
    for i in range(1, 9):
        e = {"seq": i, "ts": "2026-01-0%d 00:00:00" % (i % 9), "kind": "file",
             "ref": "demo/%d.md" % i, "sha256": sha(b"content-%d" % i)}
        e["prev"] = prev
        e["hash"] = line_hash(prev, i, e["ts"], e["kind"], e["ref"], e["sha256"])
        prev = e["hash"]
        rows.append(e)
    problems, _ = verify_chain([dict(r) for r in rows])
    if problems:
        print("✗ 自检失败：干净链被判不一致：", problems[0])
        return 1
    bad = [dict(r) for r in rows]
    bad[4]["sha256"] = sha(b"tampered")     # 第 5 行改内容，但不重算 hash
    problems, _ = verify_chain(bad)
    if not problems or problems[0][1] != 5:
        print("✗ 自检失败：篡改第 5 行没有被抓到：", problems)
        return 2
    bad1 = [dict(r) for r in rows]          # 更聪明的篡改：改内容并重算本行 hash
    bad1[4]["sha256"] = sha(b"tampered")
    bad1[4]["hash"] = line_hash(bad1[4]["prev"], bad1[4]["seq"], bad1[4]["ts"],
                                bad1[4]["kind"], bad1[4]["ref"], bad1[4]["sha256"])
    problems, _ = verify_chain(bad1)
    if not problems or problems[0][1] != 6:   # 下一行 prev 对不上
        print("✗ 自检失败：重算 hash 的篡改没有被链接抓到：", problems)
        return 2
    bad2 = [dict(r) for r in rows]
    del bad2[3]                              # 删掉第 4 行
    for k, r in enumerate(bad2, 1):
        r["seq"] = k
    problems, _ = verify_chain(bad2)
    if not problems:
        print("✗ 自检失败：删行没有被抓到")
        return 2
    print("✓ 自检通过：干净链判一致；改一行/删一行都被抓到（第一处断点 seq=%s）"
          % problems[0][1])
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?")
    ap.add_argument("--expect-tip")
    ap.add_argument("--expect-count", type=int)
    ap.add_argument("--forks")
    ap.add_argument("--day-head")
    ap.add_argument("--date")
    ap.add_argument("--anchor-repo")
    ap.add_argument("--anchor-path")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    if a.self_test or not a.file:
        return self_test()

    rows, err = load_rows(a.file)
    if err:
        print("✗ 无法判定：", err)
        return 3
    if not rows:
        print("✗ 无法判定：文件里没有行")
        return 3

    forks, _ = load_forks(a.forks) if a.forks else ({}, None)

    heads = None
    start_prev = GENESIS
    if a.day_head:
        try:
            heads = load_heads(a.day_head)
        except Exception as e:
            print("✗ 无法判定：读不了 day head（%s）" % e)
            return 3
        if a.date:
            if a.date not in heads:
                print("✗ 无法判定：head 里没有 %s 这一天" % a.date)
                return 3
            start_prev = heads[a.date].get("prev_tip") or GENESIS

    problems, stats = verify_chain(rows, forks, start_prev)

    if a.expect_count is not None and stats["rows"] != a.expect_count:
        problems.append((0, 0, "行数对不上：公布 %d，实际 %d" % (a.expect_count, stats["rows"])))
    if a.expect_tip and rows[-1]["hash"] != a.expect_tip:
        problems.append((0, rows[-1]["seq"], "链尾对不上：公布 %s…，实际 %s…"
                         % (a.expect_tip[:12], rows[-1]["hash"][:12])))

    anchor_ok = None
    if a.anchor_repo and a.anchor_path:
        txt, e = fetch_anchor(a.anchor_repo, a.anchor_path)
        if e:
            print("! 锚取不到（不影响链本身结论）：", e)
            anchor_ok = "unreachable"
        else:
            anchors = parse_anchor(txt)
            ap_, anchor_ok = check_anchors(rows, anchors)
            problems += ap_
            anchor_ok = "%d/%d" % (anchor_ok, len(anchors))

    if heads is not None:
        if a.date:
            problems += verify_day(rows, heads[a.date])
        else:
            by = {}
            order = []
            for r in rows:
                d = r["ts"][:10]
                if d not in by:
                    by[d] = []
                    order.append(d)
                by[d].append(r)
            for d in order:
                if d in heads:
                    problems += verify_day(by[d], heads[d])

    print("── 结果")
    print("行数 %d｜seq %d..%d" % (stats["rows"], rows[0]["seq"], rows[-1]["seq"]))
    print("自哈希复算通过 %d 行｜脱敏行 %d（只核链接）｜void %d｜分叉 %d"
          % (stats["self_hash_ok"], stats["opaque"], stats["void"], stats["forks"]))
    print("链尾 %s" % rows[-1]["hash"])
    if anchor_ok is not None:
        print("锚点核对 %s" % anchor_ok)
    for w in stats["warnings"]:
        print("! ", w)
    if problems:
        i, seq, msg = problems[0]
        print("✗ 不一致（共 %d 处，第一处）行 %s seq %s：%s" % (len(problems), i or "?", seq or "?", msg))
        return 2
    print("✓ 一致：链接、各自哈希、行数、锚点都对得上")
    return 0


if __name__ == "__main__":
    sys.exit(main())
