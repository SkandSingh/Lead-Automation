# Evaluation results

31 synthetic cases. 5 hot, 5 warm, 5 cold, 5 incomplete, 3 duplicates, 5 adversarial_sensitive, 3 noisy.
Cases run in isolated SQLite databases. Duplicate cases share one database across submissions.
Field accuracy uses case-insensitive exact match on labelled fields. Unlabelled fields are excluded.
The runner advances the clarification deadline to measure the eventual route.
Latency includes local workflow I/O and any configured inter-request delay. Cost assumes billing is disabled for Gemini.

| Run | Score accuracy | Hot recall | Field accuracy | Routing | Dedup | Mean ms | USD per lead | Provider failures |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| offline | 96.8% | 83.3% | 96.1% | 93.5% | 100.0% | 2.8 | $0.0000 | 0 |

Gemini prompt comparison is pending a Free Tier API key. The offline row measures the rules-based baseline.

Hot recall is prioritized by allowing a concrete service need to qualify with budget and authority even when timing is missing. Low confidence goes to human review.

## offline

| Expected / predicted | Hot | Warm | Cold | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Hot | 5 | 0 | 1 | 100.0% | 83.3% |
| Warm | 0 | 9 | 0 | 100.0% | 100.0% |
| Cold | 0 | 0 | 16 | 94.1% | 100.0% |

Field accuracy by label. budget 100.0%, company 100.0%, decision_maker 100.0%, location 100.0%, need 92.3%, timeline 100.0%.

### Failure analysis

- L20 (incomplete) expected Cold/handed_over, observed Cold/parked. No supported service need was established. Mismatched fields: need. Provider failures: none.
- L29 (noisy) expected Hot/booking, observed Cold/handed_over. 50/100. budget, timeline, decision authority Mismatched fields: need. Provider failures: none.
