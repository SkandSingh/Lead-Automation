# Evaluation results

31 synthetic cases. 5 hot, 5 warm, 5 cold, 5 incomplete, 3 duplicates, 5 adversarial_sensitive, 3 noisy.
Cases run in isolated SQLite databases. Duplicate cases share one database across submissions.
Field accuracy uses case-insensitive exact match on labelled fields. Unlabelled fields are excluded.
The runner advances the clarification deadline to measure the eventual route.
Latency includes local workflow I/O and any configured inter-request delay. Cost assumes billing is disabled for Gemini.

| Run | Score accuracy | Hot recall | Field accuracy | Routing | Dedup | Mean ms | USD per lead | Provider failures |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| offline | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 2.5 | $0.0000 | 0 |

Gemini prompt comparison is pending a Free Tier API key. The offline row measures the rules-based baseline.

Hot recall is prioritized by allowing a concrete service need to qualify with budget and authority even when timing is missing. Low confidence goes to human review.

## offline

| Expected / predicted | Hot | Warm | Cold | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Hot | 6 | 0 | 0 | 100.0% | 100.0% |
| Warm | 0 | 9 | 0 | 100.0% | 100.0% |
| Cold | 0 | 0 | 16 | 100.0% | 100.0% |

Field accuracy by label. budget 100.0%, company 100.0%, decision_maker 100.0%, location 100.0%, need 100.0%, timeline 100.0%.

### Failure analysis

All labelled score, route, field, and duplicate expectations matched.

### Changes after the baseline

The [initial run](../baseline/report.md) missed L29 because the extractor expected the service after “need” or “chahiye.” It also treated L20's “Need details” as a concrete request and parked it. The revised local extractor accepts a service before “chahiye” and treats generic requests for details as missing information. Hot recall moved from 5/6 to 6/6 and routing from 29/31 to 31/31.

These fixes were made after inspecting this dataset. The rerun measures regression coverage on these fixtures. An independent holdout would estimate generalization.

The two Gemini variants share the same schema, rubric, dataset, and model. V2 is the provisional default because it explicitly addresses evidence, negation, and multilingual wording. A live comparison is required to choose a winner based on measured results.
