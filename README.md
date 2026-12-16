# Lead Automation

A local workflow for synthetic technology-services inquiries.

```sh
uv sync
uv run uvicorn lead_automation.app:app
```

Open http://127.0.0.1:8000/docs to try the API. Set `LEAD_DB` to choose a SQLite path.

## Gemini free-tier mode

The default mode runs locally using rule-based extraction and needs no API key.
For LLM extraction, export `GEMINI_API_KEY` from a Google AI Studio project on
the Free Tier with billing disabled. Enable it for a local run with:

```sh
LEAD_LIVE=1 uv run uvicorn lead_automation.app:app
```

The default model is `gemini-3.5-flash-lite`. If needed, set `LEAD_MODEL` to a
text model listed as available under your project's free-tier limits.
`LEAD_PROMPT` selects `v1` or `v2` and defaults to `v2`. Use synthetic inquiry
data. Gemini failures go to human review with the local extraction preserved.
[Gemini Developer API pricing](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite)
