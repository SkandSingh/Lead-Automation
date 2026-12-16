# Mini PRD for inbound lead automation

## Users and problem

A technology-services team receives leads in Instagram and website inboxes.
A sales coordinator needs a single record, a useful explanation of the score,
and a clear next action. A sales lead needs to find time-sensitive projects and
claim cases that require judgment. A prospect needs a prompt, relevant reply
and an easy way to stop outreach.

## Workflow

The service captures each new inquiry, matches known identities, extracts
qualification fields, and applies the documented scoring rubric. Qualified
prospects can choose an available consultation slot. Warm prospects receive a
template-based follow-up. Clear out-of-scope inquiries are parked. A single
clarification message can include up to two questions. After 24 hours the
worker scores the available evidence and decides the next step.

The coordinator handles complaints, legal threats, abuse, requests for a person,
low confidence, unavailable booking slots, or failed automation. The review
dashboard allows a named reviewer to claim and close a case and displays the
error queue. For this assignment, channel input and Google Meet booking are
simulated, and all evaluation data are synthetic.

## Success measures

| Measure | Pilot target |
|---|---|
| Speed-to-lead | 95% of eligible first messages logged within one minute |
| Hot lead capture | At least 90% recall on a held-out labelled set |
| Handover acceptance | 90% claimed within two business hours |
| Duplicate follow-ups | Zero on known webhook replays |
| Opt-out compliance | Zero sends after a recorded opt-out |
| Booking conversion | Track completed bookings per hot lead and establish a baseline |

## Risks and rollout

Start with a synthetic replay and compare results with reviewer labels. Move
to a controlled pilot only after adding authenticated operator access,
provider idempotency, verified identity matching, retention controls, and real
calendar availability. Review false positives and false negatives weekly.
A silent provider outage should surface in the queue so owners can respond.
Free-tier limits may require splitting prompt evaluation across quota windows.
