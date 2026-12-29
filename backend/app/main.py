"""InvoiceCheck API entry point."""

from fastapi import FastAPI


app = FastAPI(title="InvoiceCheck")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
