"""InvoiceCheck API entry point."""

from fastapi import FastAPI

from .core.config import load_environment

load_environment()
app = FastAPI(title="InvoiceCheck")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
