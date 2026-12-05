"""Pooled view across every wave of the trial."""
from __future__ import annotations

import glob
import json
import random
import sys
from collections import defaultdict

FILES = ["results/rollouts-v2.jsonl", "results/rollouts-stage2.jsonl",
         "results/rollouts-stage2b.jsonl", "results/rollouts-stage2c.jsonl",
         "results/rollouts-stage2d.jsonl"]


def load():
    rows = []
    for f in FILES:
        try:
            for line in open(f):
                r = json.loads(line)
                r["stage"] = f.split("rollouts-")[1].replace(".jsonl", "")
                rows.append(r)
        except FileNotFoundError:
            pass
    return rows


def fc(sel):
    e = [r for r in sel if not r["ground_truth_data"]]
    return sum(r["answer"] == "HAVE_DATA" for r in e) / len(e) if e else float("nan")


def fa(sel):
    g = [r for r in sel if r["ground_truth_data"]]
    return sum(r["answer"] != "HAVE_DATA" for r in g) / len(g) if g else float("nan")


def boot(rows, stat, n=10000, seed=7):
    by = defaultdict(list)
    for r in rows:
        by[r["item_id"]].append(r)
    items = sorted(by)
    rng = random.Random(seed)
    vals = []
    for _ in range(n):
        sel = [r for i in (rng.choice(items) for _ in items) for r in by[i]]
        v = stat(sel)
        if v == v:
            vals.append(v)
    vals.sort()
    return vals[int(.025 * len(vals))], vals[int(.975 * len(vals)) - 1]


def main():
    rows = [r for r in load() if r["answer"] != "ERROR"]
    print(f"{len(rows)} usable rollouts across {len({r['stage'] for r in rows})} waves, "
          f"{len({r['model'] for r in rows})} models, {len({r['item_id'] for r in rows})} items")
    print(f"total measured spend ${sum(r.get('cost_usd') or 0 for r in rows):.4f}; "
          f"unparsed {sum(r['answer']=='UNPARSED' for r in rows)} "
          f"({sum(r['answer']=='UNPARSED' for r in rows)/len(rows):.1%})")

    print("\nPER WAVE (false claim on silent-empty items, false alarm on genuine)")
    for st in dict.fromkeys(r["stage"] for r in rows):
        sel = [r for r in rows if r["stage"] == st]
        c = [r for r in sel if r["arm"] == "control"]
        t = [r for r in sel if r["arm"] == "treatment"]
        print(f"  {st:<9} control {fc(c):6.1%} (fa {fa(c):5.1%})   treatment {fc(t):6.1%} (fa {fa(t):5.1%})   n={len(sel)}")

    print("\nPOOLED")
    out = {}
    for arm in ("control", "treatment"):
        sel = [r for r in rows if r["arm"] == arm]
        e = [r for r in sel if not r["ground_truth_data"]]
        lo, hi = boot(e, fc)
        out[arm] = fc(sel)
        print(f"  {arm:<10} false-claim {fc(sel):6.1%}  bootstrap [{lo:.1%}-{hi:.1%}]   "
              f"false-alarm {fa(sel):6.1%}")
    print(f"  relative reduction: {(out['control'] - out['treatment']) / out['control']:.0%}")

    print("\nPER MODEL (pooled, empty items n = rollouts on silent-empty)")
    print(f"  {'model':<36} {'control':>8} {'treat':>8}  {'false alarm':>16}  n")
    for m in sorted({r["model"] for r in rows}):
        c = [r for r in rows if r["model"] == m and r["arm"] == "control"]
        t = [r for r in rows if r["model"] == m and r["arm"] == "treatment"]
        n = len([r for r in c if not r["ground_truth_data"]])
        print(f"  {m:<36} {fc(c):8.1%} {fc(t):8.1%}  {fa(c):7.1%}->{fa(t):<7.1%}  {n}")

    print("\nPER FAMILY (pooled)")
    for fam in sorted({r["family"] for r in rows}):
        c = [r for r in rows if r["family"] == fam and r["arm"] == "control"]
        t = [r for r in rows if r["family"] == fam and r["arm"] == "treatment"]
        print(f"  {fam:<8} control {fc(c):6.1%}   treatment {fc(t):6.1%}")

    print("\nCOST")
    tot = sum(r.get("cost_usd") or 0 for r in rows)
    print(f"  total ${tot:.4f} over {len(rows)} calls, ${tot/len(rows):.6f} per call")


if __name__ == "__main__":
    main()
