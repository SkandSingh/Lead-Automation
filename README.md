# Lead Automation

A local workflow for synthetic technology-services inquiries.

```sh
uv sync
uv run uvicorn lead_automation.app:app
```

Open http://127.0.0.1:8000/docs to try the API. Set `LEAD_DB` to choose a SQLite path.
