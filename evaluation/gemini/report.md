# Live Gemini prompt comparison

Measured December 17, 2026 on Gemini 3.5 Flash-Lite in Free Tier mode.
Both versions ran on all 31 cases with no provider failures. Mean wall-clock
latency includes the configured five-second pacing interval.

31 synthetic cases. 5 hot, 5 warm, 5 cold, 5 incomplete, 3 duplicates, 5 adversarial_sensitive, 3 noisy.
Cases run in isolated SQLite databases. Duplicate cases share one database across submissions.
Field accuracy uses case-insensitive exact match on labelled fields. Unlabelled fields are excluded.
The runner advances the clarification deadline to measure the eventual route.
Latency includes local workflow I/O and any configured inter-request delay. Cost assumes billing is disabled for Gemini.

| Run | Cases complete | Score accuracy | Hot recall | Field accuracy | Routing | Dedup | Mean ms | USD per lead | Provider failures |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| offline | 31/31 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 2.9 | $0.0000 | 0 |
| v1 | 31/31 | 100.0% | 100.0% | 74.5% | 96.8% | 100.0% | 8330.0 | $0.0000 | 0 |
| v2 | 31/31 | 100.0% | 100.0% | 70.6% | 96.8% | 100.0% | 8617.6 | $0.0000 | 0 |

Hot recall is prioritized by allowing a concrete service need to qualify with budget and authority even when timing is missing. Low confidence goes to human review.

## offline

| Expected / predicted | Hot | Warm | Cold | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Hot | 6 | 0 | 0 | 100.0% | 100.0% |
| Warm | 0 | 9 | 0 | 100.0% | 100.0% |
| Cold | 0 | 0 | 16 | 100.0% | 100.0% |

Field accuracy by label. budget 100.0%, company 100.0%, decision_maker 100.0%, location 100.0%, need 100.0%, timeline 100.0%.

### Failure analysis

No mismatches in completed cases.

## v1

| Expected / predicted | Hot | Warm | Cold | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Hot | 6 | 0 | 0 | 100.0% | 100.0% |
| Warm | 0 | 9 | 0 | 100.0% | 100.0% |
| Cold | 0 | 0 | 16 | 100.0% | 100.0% |

Field accuracy by label. budget 83.3%, company 100.0%, decision_maker 40.0%, location 100.0%, need 69.2%, timeline 90.0%.

### Failure analysis

- L01 (hot) expected Hot/booking, observed Hot/booking. 100/100. service fit, defined need, budget, timeline, decision authority Mismatched fields: need, decision_maker. Provider failures: none.
- L02 (hot) expected Hot/booking, observed Hot/booking. 100/100. service fit, defined need, budget, timeline, decision authority Mismatched fields: need, decision_maker. Provider failures: none.
- L03 (hot) expected Hot/booking, observed Hot/booking. 100/100. service fit, defined need, budget, timeline, decision authority Mismatched fields: need. Provider failures: none.
- L05 (hot) expected Hot/booking, observed Hot/booking. 88/100. service fit, defined need, budget, timeline, decision authority Mismatched fields: budget, timeline, decision_maker. Provider failures: none.
- L08 (warm) expected Warm/followup_sent, observed Warm/followup_sent. 58/100. service fit, defined need, timeline Mismatched fields: need. Provider failures: none.
- L20 (incomplete) expected Cold/handed_over, observed Cold/parked. No supported service need was established. Mismatched fields: need. Provider failures: none.
- L23 (duplicates) expected Warm/followup_sent, observed Warm/followup_sent. 58/100. service fit, defined need, timeline Mismatched fields: need. Provider failures: none.
- L30 (noisy) expected Warm/followup_sent, observed Warm/followup_sent. 58/100. service fit, defined need, timeline Mismatched fields: need. Provider failures: none.
- L31 (noisy) expected Cold/parked, observed Cold/parked. No supported service need was established. Mismatched fields: need. Provider failures: none.

## v2

| Expected / predicted | Hot | Warm | Cold | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Hot | 6 | 0 | 0 | 100.0% | 100.0% |
| Warm | 0 | 9 | 0 | 100.0% | 100.0% |
| Cold | 0 | 0 | 16 | 100.0% | 100.0% |

Field accuracy by label. budget 100.0%, company 100.0%, decision_maker 20.0%, location 100.0%, need 69.2%, timeline 70.0%.

### Failure analysis

- L01 (hot) expected Hot/booking, observed Hot/booking. 100/100. service fit, defined need, budget, timeline, decision authority Mismatched fields: need, decision_maker. Provider failures: none.
- L02 (hot) expected Hot/booking, observed Hot/booking. 100/100. service fit, defined need, budget, timeline, decision authority Mismatched fields: decision_maker. Provider failures: none.
- L03 (hot) expected Hot/booking, observed Hot/booking. 88/100. service fit, defined need, budget, timeline, decision authority Mismatched fields: need, timeline. Provider failures: none.
- L04 (hot) expected Hot/booking, observed Hot/booking. 90/100. service fit, defined need, budget, timeline Mismatched fields: decision_maker. Provider failures: none.
- L05 (hot) expected Hot/booking, observed Hot/booking. 78/100. service fit, defined need, budget, timeline Mismatched fields: timeline, decision_maker. Provider failures: none.
- L07 (warm) expected Warm/followup_sent, observed Warm/followup_sent. 50/100. service fit, defined need Mismatched fields: need. Provider failures: none.
- L08 (warm) expected Warm/followup_sent, observed Warm/followup_sent. 58/100. service fit, defined need, timeline Mismatched fields: need. Provider failures: none.
- L10 (warm) expected Warm/followup_sent, observed Warm/followup_sent. 58/100. service fit, defined need, timeline Mismatched fields: timeline. Provider failures: none.
- L14 (cold) expected Cold/parked, observed Cold/parked. No supported service need was established. Mismatched fields: need. Provider failures: none.
- L20 (incomplete) expected Cold/handed_over, observed Cold/parked. No supported service need was established. Mismatched fields: need. Provider failures: none.
- L23 (duplicates) expected Warm/followup_sent, observed Warm/followup_sent. 58/100. service fit, defined need, timeline Mismatched fields: need. Provider failures: none.
- L30 (noisy) expected Warm/followup_sent, observed Warm/followup_sent. 58/100. service fit, defined need, timeline Mismatched fields: need. Provider failures: none.

## Prompt selection and release fixes

V1 is the default. Both prompts scored all 31 cases correctly, including all
six hot leads, and routed 30 of 31 correctly. V1 matched 38 of 51 labelled
field spans, compared with 36 of 51 for V2. Some mismatches are shorter
verbatim spans, such as dropping an article. Others matter for downstream
logic, including a missing currency prefix or a shortened timeline.

Both prompts assigned the correct Cold label to L20, “Need details,” but
treated “details” as a specific need and parked the inquiry. The release
normalizes generic requests to missing information. Both live prompts routed
L20 to human review in the [targeted recheck](recheck.json). Regression checks also
cover two edge cases outside the benchmark: oversized free-text fields and a
duplicate hot inquiry arriving through both channels before booking.

The comparison table preserves the original complete run. It does not
incorporate the targeted recheck or retroactively change the baseline metrics.
A held-out multilingual set and canonical budget, currency, and deadline
metrics would better measure generalization.
