# Workflow architecture

```mermaid
flowchart TD
    IG[Instagram-style webhook] --> Intake[Validate and normalize]
    WEB[Website form webhook] --> Intake
    Intake --> CRM[(SQLite CRM and event queue)]
    CRM --> Guard{Opt-out or sensitive input?}
    Guard -->|Opt-out| Stop[Cancel pending messages]
    Guard -->|Sensitive or injection| Review[Human review queue]
    Guard -->|Ordinary inquiry| Q[Qualify with Gemini or local rules]
    Q --> Schema[Validate schema and source evidence]
    Schema -->|Malformed or transient| Retry[Bounded retries and repair]
    Retry --> Q
    Retry -->|Exhausted| Error[Error queue and human review]
    Schema -->|Valid| Score[Weighted scoring in code]
    Score -->|Missing information| Ask[Clarification and 24-hour deadline]
    Ask -->|Reply| Intake
    Ask -->|Timeout| Score
    Score -->|Low confidence| Review
    Score -->|Hot| Book[Offer slots and reserve one on reply]
    Book -->|Reply| Intake
    Score -->|Warm| Warm[Personalized approved template]
    Score -->|Cold| Park[Park in CRM]
    Book --> Send[Transactional simulated outbox]
    Warm --> Send
    Ask --> Send
    Send -->|Delivery retries exhausted| Error
    Intake -->|CRM unavailable| Client[HTTP 503 for sender replay]
    CRM --> Audit[Activity history and qualification audit]
    Review --> Claim[Claim and resolve]
```

Capture inserts the event and identity keys in one transaction. The worker claims
events with a lease and processes each lead's events in order. Scoring, status
updates, and action insertion commit together. The destination for an Instagram
conversation is its sender ID and website routing requires an email or phone.
A shared identifier can join channels. Conflicting identifiers return HTTP 409
for manual correction. The simulator records message delivery in the same
database. A future real transport needs a provider idempotency key.

The audit references each inbound event and records source and message length.
The event table holds the original input for workflow processing. The
qualification audit records output field presence, model, prompt, retries and
tokens. The qualified values live in the CRM. Score signals and outbound
actions are written to activity, without duplicating message bodies or
contact details into the log. The local CRM contains synthetic contact data.
