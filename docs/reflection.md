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
holdout is the next quality check. V1 matched V2 on scores and hot recall and
extracted more exactly matching fields. Both needed a shared check for generic
requests. The benchmark used $0 in provider charges on the Free Tier. V1 averaged
8.3 seconds per case with a five-second pacing interval. The offline workflow
averaged 2.9 milliseconds per case. [Live Gemini comparison](../evaluation/gemini/report.md)

In a production pilot, I would prioritize authenticated access and verified
identities, then use real messaging and calendar adapters with provider
idempotency and explicit consent. I'd add separate product metrics for reviewed
false negatives and consultation conversion before changing scoring thresholds.

An AI coding assistant supported architecture, implementation, testing,
evaluation, documentation, and demo production. The scoring, matching,
privacy, and retry choices are documented for the walkthrough.
