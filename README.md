# Lead Automation

A local workflow for synthetic technology-services inquiries.

```sh
uv sync
uv run uvicorn lead_automation.app:app
```

Open http://127.0.0.1:8000/docs to try the API. Set `LEAD_DB` to choose a SQLite path.

## Deploy the demo on Render Free

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https%3A%2F%2Fgithub.com%2FSkandSingh%2FLead-Automation)

Create one **Free** web service using the Blueprint. After the deploy goes
live, open its URL and sign in as `demo` with the generated
`LEAD_DEMO_PASSWORD` from the service's **Environment** page. Visit `/docs`
to submit the synthetic webhook examples below and `/` to see their results.

The Blueprint uses local qualification and simulated delivery. Render Free
spins down after inactivity, and the demo's SQLite records can reset on
sleep, restart, or redeployment.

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

1. Start the server and open the [local CRM](http://127.0.0.1:8000/).
2. In [API docs](http://127.0.0.1:8000/docs), post to `/webhooks/website`:

   ```json
   {"submission_id":"demo-1","email":"sam@example.com","message":"I need an ecommerce website. Budget is USD 5000. Next week. I am the founder."}
   ```

3. Reload the CRM after the worker runs. Send `BOOK 1` with the same email
   and a fresh submission ID to complete the simulated booking.
4. Post an Instagram-style inquiry to `/webhooks/instagram`:

   ```json
   {"event_id":"ig-1","sender_id":"synthetic-user","text":"I need a CRM dashboard. Next month.","contact":{"email":"alex@example.com"}}
   ```

HTTP 202 means the event is persisted for asynchronous processing. A replay
returns the original lead ID and `replay: true`. A transient CRM write failure
returns 503 with `Retry-After`. Replay the same event ID after recovery.

Use synthetic data. Local development uses the default loopback bind.
`LEAD_DEMO_PASSWORD` protects the hosted dashboard and API. SQLite is
the CRM, and messages and bookings are simulated. The message cap is three
per lead. Repeat submissions from both sources merge on normalized e-mail
or international phone number. Without a shared identifier, an Instagram
sender can be recognized only within Instagram. Event IDs are source-scoped.

## Verification and submission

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
- [Narrated demo video](demo/lead-automation.mp4) (3:43)
