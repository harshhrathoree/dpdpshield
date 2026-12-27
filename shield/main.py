"""The web app. Start it with: uv run uvicorn shield.main:app --reload"""

from fastapi import FastAPI

from shield.config import Settings

# Read the settings first, so a missing key stops the app at startup
# instead of causing a confusing error on the first request.
settings = Settings()

app = FastAPI(title="DPDP Shield")


@app.get("/health")
def health():
    """Says the app is running. Monitoring tools call this every few seconds."""
    return {"status": "ok"}
