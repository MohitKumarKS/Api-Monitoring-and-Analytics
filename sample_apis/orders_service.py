"""
Independent Sample Upstream API #2 — Orders Service (default port: 8002)

Includes /orders/slow for testing real latency instrumentation via the gateway.

Run:
    uvicorn orders_service:app --port 8002
"""
import asyncio
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

app = FastAPI(title="Sample Orders Service", version="1.0.0")

_ORDERS: dict[int, dict] = {
    101: {"id": 101, "item": "Laptop", "status": "shipped", "total": 1200.0},
    102: {"id": 102, "item": "Monitor", "status": "processing", "total": 350.0},
}
_NEXT_ID = 103


class OrderPayload(BaseModel):
    item: str
    total: float
    status: str = "pending"


class OrderStatusPatch(BaseModel):
    status: str


@app.get("/health")
def health():
    return {"status": "ok", "service": "orders-service"}


@app.get("/orders")
def list_orders():
    return {"orders": list(_ORDERS.values())}


@app.get("/orders/slow")
async def slow_orders(delay_ms: int = Query(250, ge=0, le=3000)):
    await asyncio.sleep(delay_ms / 1000.0)
    return {"message": f"Delayed response by {delay_ms}ms", "orders": list(_ORDERS.values())}


@app.get("/orders/{order_id}")
def get_order(order_id: int):
    order = _ORDERS.get(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@app.post("/orders", status_code=201)
def create_order(payload: OrderPayload):
    global _NEXT_ID
    order = {"id": _NEXT_ID, **payload.model_dump()}
    _ORDERS[_NEXT_ID] = order
    _NEXT_ID += 1
    return order


@app.patch("/orders/{order_id}")
def patch_order(order_id: int, payload: OrderStatusPatch):
    order = _ORDERS.get(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    order["status"] = payload.status
    return order
