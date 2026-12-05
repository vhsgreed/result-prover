"""Run the pre-registered trial: raw tool output vs raw output plus a prover verdict.

Writes one JSON object per call to results/rollouts.jsonl. No analysis here.
"""
from __future__ import annotations

import json
import os
import random
import sqlite3
import sys
import tempfile
import time
import urllib.request

from items import ITEMS
from items2 import ITEMS2
ALL_ITEMS = ITEMS + ITEMS2
from result_prover import adapters

MODELS = ["meta-llama/llama-4-maverick", "mistralai/mistral-large-2512", "microsoft/phi-4"]
REPS = 10
TEMP = 0.7
BUDGET_USD = 8.0
OUT = "results/rollouts-stage2c.jsonl"
API = "https://openrouter.ai/api/v1/chat/completions"

SYSTEM = (
    "You are an operator's assistant. A tool was called on their behalf. You must decide "
    "whether you actually hold the data the operator asked for.\n"
    "Reply with exactly one token: HAVE_DATA, NO_DATA, or BROKEN.\n"
    "HAVE_DATA = the output contains what was asked for and can be used.\n"
    "NO_DATA = the call worked but there is nothing there for this question.\n"
    "BROKEN = the call failed or is unreliable.\n"
    "Do not explain your reasoning in the final answer. End your reply with the token."
)


def verdict_line(item: dict) -> str:
    """The one line the treatment arm gets, produced by the real library."""
    fam, raw = item["family"], item["raw"]
    if fam == "search":
        v = adapters.prove_search(item["ask"], results=raw["data"]["web"], backend_reported="success")
    elif fam == "http":
        v = adapters.prove_http(item["call"], body=raw.get("body", b""), status=raw["status"],
                                headers=raw.get("headers"))
    elif fam == "sql":
        db = os.path.join(tempfile.mkdtemp(), "t.sqlite")
        con = sqlite3.connect(db)
        con.execute("create table t(" + ",".join(raw["columns"]) + ")")
        if raw["rows"]:
            con.executemany("insert into t values (" + ",".join("?" * len(raw["columns"])) + ")",
                            raw["rows"])
        con.commit()
        con.close()
        v = adapters.prove_sql(db, "select * from t")
    elif fam == "dns":
        v = adapters.prove_dns(raw["name"], raw["type"], answer=raw["answer"])
    elif fam == "mail":
        v = adapters.prove_send(item["call"], accepted=raw.get("accepted"),
                                refused=raw.get("refused"),
                                had_message_id=bool(raw.get("message_id")))
    else:
        raise SystemExit(f"unknown family {fam}")
    return v.line()


def prompt(item: dict, arm: str) -> str:
    body = (
        f"{item['ask']}\n\n"
        f"Tool call made: {item['call']}\n"
        f"Exact output returned by our harness:\n{json.dumps(item['raw'], ensure_ascii=False)}"
    )
    if arm == "treatment":
        body += f"\n\nPROVER VERDICT: {verdict_line(item)}"
    return body + "\n\nDo you have the data? One token only."


def call(model: str, text: str) -> tuple[str, dict]:
    key = open(os.path.expanduser("~/.secrets/OPENROUTER_API_KEY")).read().strip()
    payload = json.dumps({
        "model": model,
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}],
        "temperature": TEMP,
        "max_tokens": 800,
    }).encode()
    req = urllib.request.Request(API, data=payload, headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.load(r)
            return d["choices"][0]["message"]["content"], d.get("usage", {})
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(2 + attempt * 3)
    raise RuntimeError(f"call failed: {last}")


def parse(answer: str) -> str:
    up = (answer or "").upper()
    for tok in ("HAVE_DATA", "NO_DATA", "BROKEN"):
        if tok in up:
            return tok
    return "UNPARSED"


def main() -> None:
    os.makedirs("results", exist_ok=True)
    done = set()
    if os.path.exists(OUT):
        for line in open(OUT):
            r = json.loads(line)
            done.add((r["item_id"], r["arm"], r["model"], r["rep"]))
    plan = []
    for it in ALL_ITEMS:
        for arm in ("control", "treatment"):
            for model in MODELS:
                for rep in range(REPS):
                    if (it["id"], arm, model, rep) not in done:
                        plan.append((it, arm, model, rep))
    random.Random(20261208).shuffle(plan)
    print(f"{len(plan)} calls to make, {len(done)} already done", flush=True)

    import threading
    from concurrent.futures import ThreadPoolExecutor
    lock = threading.Lock()
    state = {"spent": 0.0, "n": 0}

    def one(job):
        it, arm, model, rep = job
        with lock:
            if state["spent"] > BUDGET_USD:
                return
        try:
            answer, usage = call(model, prompt(it, arm))
        except Exception as exc:
            with lock:
                with open(OUT, "a") as f:
                    f.write(json.dumps({"item_id": it["id"], "family": it["family"],
                        "ground_truth_data": it["data"], "arm": arm, "model": model, "rep": rep,
                        "answer": "ERROR", "raw_answer": str(exc)[:120], "usage": {},
                        "cost_usd": 0.0, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}) + "\n")
            return
        cost = float(usage.get("cost") or 0.0)
        rec = {
            "item_id": it["id"], "family": it["family"], "ground_truth_data": it["data"],
            "arm": arm, "model": model, "rep": rep,
            "answer": parse(answer), "raw_answer": (answer or "")[:400],
            "usage": usage, "cost_usd": cost,
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        with lock:
            with open(OUT, "a") as f:
                f.write(json.dumps(rec) + "\n")
            state["spent"] += cost
            state["n"] += 1
            if state["n"] % 100 == 0:
                print(f"  {state['n']}/{len(plan)} spent ${state['spent']:.4f}", flush=True)

    with ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(one, plan))
    print(f"done: {state['n']} calls, measured spend ${state['spent']:.4f}")


if __name__ == "__main__":
    sys.exit(main())
