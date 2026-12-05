# result-prover

A tool result cannot tell an agent whether the backend answered nothing or failed and said
nothing. This package turns a call into a verdict with the evidence attached.

```python
from result_prover import adapters

v = adapters.prove_search("svenska bokföringsbyråer", results=[], backend_reported="success")
print(v.status)   # Status.EMPTY
print(v.line())   # search:EMPTY | ... | backend reported 'success' but returned 0 results ...
```

Four statuses:

| status | meaning |
|---|---|
| `ok` | the call did what it says and returned something |
| `empty` | the call succeeded and returned nothing (a real "no results") |
| `error` | the call failed, with a reason |
| `suspicious` | succeeded, but the result contradicts what the call is for (a 200 with an empty body, a login wall, resolvers disagreeing, a message with no Message-ID) |

Adapters cover web search, HTTP fetch, SQLite, DNS and mail send. Every adapter accepts a
recorded result as well as a live call, so the same code can be replayed in a test.

## Why it exists

Four failures in one working session on 2026-12-05, all the same shape, each caught by a
human or by luck rather than by the tooling:

1. A search backend returned `{"success": true, "results": []}` for five queries in a row.
   Empty success is indistinguishable from "nothing exists" without a verdict.
2. An HTTP check returned 200 with a zero byte body and was read as "the page is fine".
3. A DNS answer from one resolver was taken as the registry's state while a second resolver
   still held the old delegation.
4. A script fetched 200 from a host whose analytics recorded nothing, because the visitor
   user agent was a bot.

## Test

17 unit tests, no network needed:

```bash
python3 -m venv .venv && .venv/bin/pip install pytest
.venv/bin/python -m pytest -q
```

## Randomised trial

`PREREGISTRATION.md` fixes the design and the decision rule. `items.py` holds the 40 tool
results, `rct.py` runs 800 calls against two cheap models, `analyze.py` produces the table.
Raw rollouts for both runs are in `results/`.

Measured outcome, reported as it came out: the verdict line cut false claims of "I have the
data" on silent-empty results from 27.5 percent to 18.5 percent pooled, which is a 33 percent
relative drop and short of the pre-registered 50 percent bar. It did not increase false alarms
(18.5 percent to 13.5 percent). The effect is model dependent: 43 to 26 percent on
qwen3.7-flash (paired exact p = 0.008) and 12 to 11 percent on deepseek-v4.1-flash (p = 1.0).
By its own rule the wrapper is not adopted fleet wide.

Total cost of the trial: 0.079 USD.

MIT.
