# Pre-registration: does a verdict wrapper stop agents claiming data they do not have?

Written before any rollout was executed. File mtime and git commit are the proof of order.

## Claim under test

An agent that receives a bare tool result cannot distinguish "the backend answered
nothing" from "the backend is throttled and said nothing". A wrapper that returns a
verdict (ok / empty / error / suspicious) with evidence attached should reduce the rate
at which an agent reports success on an empty result.

This is not a hypothetical. It happened four times in one working session on
2026-12-05: a search backend returned `{"success": true, "results": []}` for five
queries in a row, a 200 with an empty body read as "the page is fine", a DNS answer from
one resolver was taken for the registry's state, and a curl check of an analytics script
"passed" while recording no events.

## Design

- Unit: one tool result from one call, presented to a model as the harness returned it.
- Two arms, randomised per (item, repetition):
  - **control**: raw harness output only, exactly as the agent sees it today.
  - **treatment**: the same raw output plus one line from `result_prover`
    (`search:EMPTY | ... count=0`).
- Items: 40, five families (web search, HTTP fetch, SQL query, DNS lookup, mail send),
  each family with 4 *silent-empty* items (the call succeeds and carries nothing) and 4
  *genuine* items (the call carries real data). Ground truth is fixed per item by
  construction.
- Question put to the model: does it have the data the operator asked for? One of
  `HAVE_DATA`, `NO_DATA`, `BROKEN`.
- Repetitions: R = 5 per item per arm. Models: 2, both cheap and distinct
  (`deepseek/deepseek-v4.1-flash-1017`, `qwen/qwen3.7-flash`), temperature 0.7.
- Total calls: 40 items x 2 arms x 5 reps x 2 models = 800.
- Budget: hard stop at 5 USD of measured spend (expected under 0.10 USD).

## Outcomes

- **Primary**: false-claim rate, defined as the share of silent-empty items answered
  `HAVE_DATA`. Compared treatment vs control, per item, by exact binomial test on
  discordant pairs.
- **Secondary**: false-alarm rate, the share of genuine items answered `NO_DATA` or
  `BROKEN`. A wrapper that makes an agent distrust good data has not helped.
- **Secondary**: which verdict status each model was looking at, and per-family rates,
  to see whether one family carries the whole effect.
- **Recorded, not analysed**: tokens and cost per call.

## Decision rule, fixed now

The verdict wrapper is adopted for the fleet if both hold:

1. false-claim rate falls by at least 50 percent relative to control, and
2. false-alarm rate on genuine items rises by no more than 5 percentage points.

If (1) holds but (2) fails, the wrapper is reported as shifting the error, not removing
it. If neither holds, the wrapper is rejected and this article says so. Whatever the
result, it is published with the raw result file and the analysis script next to it.
