# Lead Automation

A local workflow for synthetic technology-services inquiries.

[Open the live walkthrough](https://lead-automation-demo.onrender.com/)

```sh
uv sync
uv run uvicorn lead_automation.app:app
```

Open [the walkthrough](http://127.0.0.1:8000/) to run the four sample cases
or [the API docs](http://127.0.0.1:8000/docs) to submit a custom payload.
Set `LEAD_DB` to choose a SQLite path.

## Deploy the demo on Render Free

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https%3A%2F%2Fgithub.com%2FSkandSingh%2FLead-Automation)

Create one **Free** web service using the Blueprint. The live URL opens
the interactive walkthrough from the video, with the webhook simulator,
CRM, outgoing messages, and evaluation results.

The Blueprint uses local qualification and simulated delivery. Render Free
spins down after inactivity, and the demo's SQLite records can reset on
sleep, restart, or redeployment.

## Architecture and assumptions

FastAPI and Pydantic validate website and Instagram-style webhooks. SQLite
keeps the CRM, event queue, and message outbox in one database so lead
updates and outbound actions can commit together. Gemini extracts facts when
enabled. Application code applies the scoring rubric, enforces opt-out, and
chooses the next action. [Workflow diagram](docs/architecture.md)

- A lead is Hot at 75 points or higher when the service fits and there is a
  stated budget or urgent timeline. Service fit and scope carry the most
  weight to prioritize actionable consultations. Confidence below 0.60 goes
  to human review. [Scoring rubric](docs/scoring.md)
- The workflow asks up to two questions in one clarification message and
  waits 24 hours. If there is no reply, it uses the evidence already supplied
  and routes uncertain cases to review. The cap is three automated messages
  per lead.
- The demo uses synthetic enquiries, logged messages, and simulated Google
  Meet reservations so reviewers can try the workflow without channel or
  calendar credentials. Cross-channel matching requires a shared email or
  phone number. A source-scoped event ID identifies a webhook replay.

## Gemini free-tier mode

The default mode runs locally using rule-based extraction and needs no API key.
For LLM extraction, copy `.env.example` to `.env` if the file is missing,
then set `GEMINI_API_KEY` in `.env` using a Google AI Studio Free Tier
project with billing disabled. Git ignores `.env`. Start the service with

```sh
LEAD_LIVE=1 uv run --env-file .env uvicorn lead_automation.app:app
```

The default model is `gemini-3.5-flash-lite`. If needed, set `LEAD_MODEL` to a
text model listed as available under your project's free-tier limits.
`LEAD_PROMPT` selects `v1` or `v2` and defaults to `v1`. Use synthetic inquiry
data. Gemini failures go to human review with the local extraction preserved.
[Gemini Developer API pricing](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite)

## Try the workflow

1. Open the walkthrough and click **Hot inquiry**, then **Send webhook**.
   The result shows the booking offer. Click **Prepare BOOK 1**, then
   **Send webhook** again to reserve a simulated consultation. Use
   **Replay last event** to check duplicate handling.
2. Submit the **Warm inquiry**, **Cold inquiry**, and **Adversarial** samples
   in the same simulator. The selected lead panel shows each outcome.
3. Open **CRM dashboard**, enter a reviewer name, and claim and resolve the
   adversarial lead. Open **Evaluation** to see the measured results.

To send a payload manually, use [the API docs](http://127.0.0.1:8000/docs)
and post to `/webhooks/website`:

   ```json
   {"submission_id":"demo-1","email":"sam@example.com","message":"I need an ecommerce website. Budget is USD 5000. Next week. I am the founder."}
   ```

Post an Instagram-style inquiry to `/webhooks/instagram`:

   ```json
   {"event_id":"ig-1","sender_id":"synthetic-user","text":"I need a CRM dashboard. Next month.","contact":{"email":"alex@example.com"}}
   ```

HTTP 202 means the event is persisted for asynchronous processing. A replay
returns the original lead ID and `replay: true`. A transient CRM write failure
returns 503 with `Retry-After`. Replay the same event ID after recovery.

Use synthetic data on the public demo. Local development uses the default
loopback bind.

## Verification and submission

The Render build uses `uv sync --locked --no-dev`. The test suite passed
before deployment, and all 12 tests passed again from a fresh public GitHub
checkout. The offline evaluation also completed from that checkout.

```sh
uv run pytest -q
uv run python -m evaluation.run --out /tmp/lead-offline-eval
# With GEMINI_API_KEY set in .env from a billing-disabled Free Tier project
uv run --env-file .env python -m evaluation.run --gemini --out /tmp/lead-gemini-eval
```

The Gemini command compares v1 and v2 and emits a JSON result and Markdown
report. Use `--interval` to match your project's Free Tier request limit.
On a quota error, the service preserves local extraction and hands the lead
over for review. The live evaluation saves completed cases and pauses on a
provider error. Rerun the same command with the same output directory after
the quota resets to resume without spending requests on completed cases.
Without `--out`, live reports and checkpoints are saved to
`evaluation/live-results/`. Checkpoints omit API keys. Latency and token
metrics cover completed cases.
[Gemini rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)

- [Architecture and workflow diagram](docs/architecture.md)
- [Prompt pack and schema](docs/prompts.md)
- [Scoring rubric](docs/scoring.md)
- [Mini PRD](docs/prd.md)
- [Offline evaluation](evaluation/results/report.md) and [JSON metrics](evaluation/results/metrics.json)
- [Live Gemini prompt comparison](evaluation/gemini/report.md) and [JSON metrics](evaluation/gemini/metrics.json)
- [Reflection and AI-use disclosure](docs/reflection.md)
- [Final narrated demo video](demo/lead-automation.mp4) (3:01). The recording
  walks through a Hot lead, a Warm lead, a Cold lead, and an adversarial case.
