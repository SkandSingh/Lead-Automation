from fastapi import FastAPI

app = FastAPI(title="Lead Automation")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
