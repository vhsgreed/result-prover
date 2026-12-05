# Stage 2 amendment: a bigger, better powered trial

Written after stage 1 was analysed and before any stage-2 call was made. Stage 1 is not
rewritten; it is reported as discovery.

## Why

Stage 1 had 40 items, 2 models, 5 repetitions, 800 calls and 0.079 USD. It found a 33
percent relative reduction in false claims, short of the 50 percent bar, with the whole
effect in the weaker model. Two problems made that result untrustworthy rather than wrong:

1. Power. With 20 silent-empty items per arm and 5 repetitions, the item-level paired test
   had almost no chance of resolving anything short of a very large effect.
2. Coverage. Two cheap models, both from the same broad capability tier on this task, and
   40 items written by the person who wrote the library.

## What changes

| | Stage 1 | Stage 2 |
|---|---|---|
| Items | 40 | 100 (the 40 plus 60 new, written with different wording and payloads) |
| Models | 2 | 6, spanning price tiers: qwen3.7-flash, deepseek-v4.1-flash, ministral-8b, glm-5.3-flash, claude-haiku-5.5, gpt-5-mini |
| Repetitions | 5 | 15 |
| Calls | 800 | 18,000 |
| Budget | 5 USD cap | 15 USD cap, expected spend 8 to 10 USD |
| Primary analysis | item-level paired test | item-clustered bootstrap CI (10,000 resamples) and a mixed model view by model |
| Confirmatory set | all 40 | the 60 **new** items only, with the 40 reported separately as replication |

## Unchanged

- The two arms, the three-way question, the ground truth per item, temperature 0.7.
- The primary outcome: false claim on a silent-empty result, answered HAVE_DATA.
- The decision rule: adopt only if the false-claim rate falls at least 50 percent relative
  and false alarms rise no more than 5 percentage points.
- The commitment to publish whatever comes out, with raw rollouts.

## Added secondaries, declared now

- Model by arm interaction: does the benefit concentrate in weaker models, as stage 1
  suggested, or is it general?
- Bootstrap over items rather than calls, because repetitions of the same item are not
  independent.
- Cost per call per model, so the reader can price the wrapper.
