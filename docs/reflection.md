# Reflection

The most useful separation was between extraction and action. The model
proposes evidence spans, and code decides whether those facts justify a
score or message. That makes the rules inspectable and keeps the workflow
testable without a provider. The database transaction prevents a replay from
creating a duplicate message, and opt-out is applied before the simulated
delivery step.

Two initial fixture failures exposed gaps in local interpretation. The
extractor missed a service before “chahiye” and treated “Need details” as
specific. The fixes improved the same dataset, so an independent labelled
holdout is the next quality check. The [live Gemini comparison](../evaluation/gemini/report.md) measured the
two prompt variants. V1 matched the expected scores and hot recall of V2
and extracted more exactly matching fields. Both needed a shared check
for generic requests. The report includes token counts and notes the effect
of pacing on measured latency.

In a production pilot, I would prioritize authenticated access and verified
identities, then use real messaging and calendar adapters with provider
idempotency and explicit consent. I'd add separate product metrics for reviewed
false negatives and consultation conversion before changing scoring thresholds.

Codex assisted with architecture, implementation, tests, evaluation fixtures
and reporting, documentation, and demo production. The scoring, matching,
privacy, and retry choices are documented for walkthrough discussion.
