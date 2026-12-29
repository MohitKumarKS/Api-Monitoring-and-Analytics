"""
Independent Sample Upstream API #1 — Users Service (default port: 8001)

Run:
    uvicorn users_service:app --port 8001
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Sample Users Service", version="1.0.0")

_USERS: dict[int, dict] = {
    1: {"id": 1, "name": "Alice", "role": "admin"},
    2: {"id": 2, "name": "Bob", "role": "developer"},
}
_NEXT_ID = 3


class UserPayload(BaseModel):
    name: str
    role: str = "developer"


@app.get("/health")
def health():
    return {"status": "ok", "service": "users-service"}


@app.get("/users")
def list_users():
    return {"users": list(_USERS.values())}


@app.get("/users/{user_id}")
def get_user(user_id: int):
    user = _USERS.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@app.post("/users", status_code=201)
def create_user(payload: UserPayload):
    global _NEXT_ID
    user = {"id": _NEXT_ID, "name": payload.name, "role": payload.role}
    _USERS[_NEXT_ID] = user
    _NEXT_ID += 1
    return user


@app.put("/users/{user_id}")
def update_user(user_id: int, payload: UserPayload):
    if user_id not in _USERS:
        raise HTTPException(status_code=404, detail="User not found")
    _USERS[user_id].update({"name": payload.name, "role": payload.role})
    return _USERS[user_id]


@app.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: int):
    if user_id not in _USERS:
        raise HTTPException(status_code=404, detail="User not found")
    del _USERS[user_id]
