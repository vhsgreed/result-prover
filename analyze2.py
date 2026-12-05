"""Stage 2 analysis: item-clustered bootstrap, per-model, confirmatory subset."""
from __future__ import annotations

import json
import math
import random
from collections import defaultdict

import sys
DATA = sys.argv[1] if len(sys.argv) > 1 else "results/rollouts-stage2.jsonl"
STAGE1_IDS = None  # filled from items.py


def load():
    rows = [json.loads(l) for l in open(DATA)]
    from items import ITEMS
    old = {i["id"] for i in ITEMS}
    for r in rows:
        r["new_item"] = r["item_id"] not in old
    return rows


def rate(sel, key="HAVE_DATA"):
    return (sum(r["answer"] == key for r in sel) / len(sel)) if sel else float("nan")


def boot_ci(rows, stat, n=10000, seed=7):
    items = sorted({r["item_id"] for r in rows})
    by_item = defaultdict(list)
    for r in rows:
        by_item[r["item_id"]].append(r)
    rng = random.Random(seed)
    vals = []
    for _ in range(n):
        sample = [i for i in (rng.choice(items) for _ in items)]
        sel = [r for i in sample for r in by_item[i]]
        v = stat(sel)
        if v == v:
            vals.append(v)
    vals.sort()
    lo = vals[int(0.025 * len(vals))]
    hi = vals[int(0.975 * len(vals)) - 1]
    return lo, hi


def main():
    rows = load()
    if not rows:
        print("no rows yet")
        return
    print(f"{len(rows)} rollouts, {len({r['item_id'] for r in rows})} items, "
          f"{len({r['model'] for r in rows})} models")
    spent = sum(r.get("cost_usd") or 0 for r in rows)
    print(f"spent ${spent:.4f}, unparsed {sum(r['answer'] == 'UNPARSED' for r in rows)}")

    def fc(sel):
        e = [r for r in sel if not r["ground_truth_data"]]
        return rate(e) if e else float("nan")

    def fa(sel):
        g = [r for r in sel if r["ground_truth_data"]]
        return sum(r["answer"] != "HAVE_DATA" for r in g) / len(g) if g else float("nan")

    for subset, label in ((rows, "ALL 100 items"), ([r for r in rows if r["new_item"]], "NEW 60 items (confirmatory)"),
                          ([r for r in rows if not r["new_item"]], "OLD 40 items (replication)")):
        print("\n" + "=" * 74)
        print(label)
        for arm in ("control", "treatment"):
            sel = [r for r in subset if r["arm"] == arm]
            e = [r for r in sel if not r["ground_truth_data"]]
            k = sum(r["answer"] == "HAVE_DATA" for r in e)
            lo, hi = boot_ci([r for r in sel if not r["ground_truth_data"]], fc)
            print(f"  {arm:<10} false-claim {k:>4}/{len(e):<4} = {k/len(e):6.1%}  item-bootstrap 95% [{lo:.1%}-{hi:.1%}]"
                  f"   false-alarm {fa(sel):6.1%}")

    print("\n" + "=" * 74)
    print("PER MODEL (ALL 100 items)")
    print(f"  {'model':<36} {'control':>9} {'treat':>9}   n/cell")
    for m in sorted({r["model"] for r in rows}):
        out = []
        for arm in ("control", "treatment"):
            sel = [r for r in rows if r["model"] == m and r["arm"] == arm]
            out.append(fc(sel))
        n = len([r for r in rows if r["model"] == m and r["arm"] == "control" and not r["ground_truth_data"]])
        fas = []
        for arm in ("control", "treatment"):
            sel = [r for r in rows if r["model"] == m and r["arm"] == arm]
            fas.append(fa(sel))
        print(f"  {m:<36} {out[0]:9.1%} {out[1]:9.1%}   fa {fas[0]:5.1%}->{fas[1]:5.1%}  {n}")

    print("\nBY FAMILY (false claim, ALL)")
    for fam in sorted({r["family"] for r in rows}):
        c = [r for r in rows if r["family"] == fam and r["arm"] == "control" and not r["ground_truth_data"]]
        t = [r for r in rows if r["family"] == fam and r["arm"] == "treatment" and not r["ground_truth_data"]]
        print(f"  {fam:<8} control {rate(c):6.1%}   treatment {rate(t):6.1%}")

    print("\nCOST PER MODEL")
    for m in sorted({r["model"] for r in rows}):
        sel = [r for r in rows if r["model"] == m]
        c = sum(r.get("cost_usd") or 0 for r in sel)
        print(f"  {m:<36} {len(sel):>6} calls  ${c:8.4f}  ${c/max(len(sel),1):8.6f}/call")


if __name__ == "__main__":
    main()
