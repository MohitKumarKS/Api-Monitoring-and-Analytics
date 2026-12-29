"""
Independent Sample Upstream API #3 — Payments Service (default port: 8003)

Includes /payments/fail for testing real HTTP 500 error-rate tracking and risk scoring.

Run:
    uvicorn payments_service:app --port 8003
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Sample Payments Service", version="1.0.0")

_TRANSACTIONS: list[dict] = [
    {"id": "tx_1", "amount": 49.99, "currency": "USD", "status": "succeeded"},
]


class ChargePayload(BaseModel):
    amount: float
    currency: str = "USD"


@app.get("/health")
def health():
    return {"status": "ok", "service": "payments-service"}


@app.get("/payments")
def list_payments():
    return {"transactions": _TRANSACTIONS}


@app.post("/payments/charge", status_code=201)
def charge(payload: ChargePayload):
    if payload.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")
    tx = {
        "id": f"tx_{len(_TRANSACTIONS) + 1}",
        "amount": payload.amount,
        "currency": payload.currency.upper(),
        "status": "succeeded",
    }
    _TRANSACTIONS.append(tx)
    return tx


@app.get("/payments/fail")
def simulate_failure():
    raise HTTPException(status_code=500, detail="Upstream payment processor error")
