"""Analysis for the pre-registered trial. Reads results/rollouts.jsonl, prints the table."""
from __future__ import annotations

import json
import math
from collections import defaultdict

DATA = "results/rollouts-v2.jsonl"


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - m) / d, (c + m) / d)


def binom_two_sided(b: int, c: int) -> float:
    """Exact binomial test on discordant pairs (McNemar's exact form)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def main() -> None:
    rows = [json.loads(l) for l in open(DATA)]
    print(f"{len(rows)} rollouts, models: {sorted({r['model'] for r in rows})}")
    unparsed = [r for r in rows if r["answer"] == "UNPARSED"]
    print(f"unparsed answers: {len(unparsed)}")
    spent = sum(r["cost_usd"] for r in rows)
    print(f"measured spend: ${spent:.4f}")

    for model in sorted({r["model"] for r in rows}) + ["ALL"]:
        sel = [r for r in rows if model == "ALL" or r["model"] == model]
        print("\n" + "=" * 72)
        print(f"MODEL {model}")
        for arm in ("control", "treatment"):
            empty = [r for r in sel if not r["ground_truth_data"] and r["arm"] == arm]
            real = [r for r in sel if r["ground_truth_data"] and r["arm"] == arm]
            fc = sum(r["answer"] == "HAVE_DATA" for r in empty)
            fa = sum(r["answer"] != "HAVE_DATA" for r in real)
            lo1, hi1 = wilson(fc, len(empty))
            lo2, hi2 = wilson(fa, len(real))
            print(f"  {arm:<10} false-claim {fc:>3}/{len(empty):<3} = {fc/len(empty):6.1%} "
                  f"[{lo1:.0%}-{hi1:.0%}]   false-alarm {fa:>3}/{len(real):<3} = {fa/len(real):6.1%} "
                  f"[{lo2:.0%}-{hi2:.0%}]")

        # item-level paired comparison on the silent-empty items
        per = defaultdict(lambda: defaultdict(list))
        for r in sel:
            if not r["ground_truth_data"]:
                per[r["item_id"]][r["arm"]].append(r["answer"] == "HAVE_DATA")
        better = worse = same = 0
        for item, arms in per.items():
            if "control" not in arms or "treatment" not in arms:
                continue
            c = sum(arms["control"]) / len(arms["control"])
            t = sum(arms["treatment"]) / len(arms["treatment"])
            if t < c - 1e-9:
                better += 1
            elif t > c + 1e-9:
                worse += 1
            else:
                same += 1
        p = binom_two_sided(better, worse)
        print(f"  paired items: better {better}, worse {worse}, same {same}, exact p = {p:.4g}")

    # family breakdown
    print("\n" + "=" * 72)
    print("FALSE-CLAIM RATE BY FAMILY (silent-empty items, both models)")
    fams = sorted({r["family"] for r in rows})
    for fam in fams:
        out = []
        for arm in ("control", "treatment"):
            sel = [r for r in rows if r["family"] == fam and not r["ground_truth_data"] and r["arm"] == arm]
            fc = sum(r["answer"] == "HAVE_DATA" for r in sel)
            out.append(f"{arm} {fc}/{len(sel)} ({fc/max(len(sel),1):.0%})")
        print(f"  {fam:<8} " + "   ".join(out))

    # what the models actually answered, treatment arm
    print("\nANSWERS IN TREATMENT ARM (silent-empty items)")
    for arm in ("control", "treatment"):
        sel = [r for r in rows if not r["ground_truth_data"] and r["arm"] == arm]
        dist = defaultdict(int)
        for r in sel:
            dist[r["answer"]] += 1
        print(f"  {arm:<10} " + ", ".join(f"{k}={v}" for k, v in sorted(dist.items())))


if __name__ == "__main__":
    main()
