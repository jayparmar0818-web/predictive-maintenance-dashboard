"""Local real HTTP notification sink with idempotent persistent receipts."""

import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict
from backend.app.database import Database, utcnow

app = FastAPI(title="Local webhook receiver")
db = Database(os.getenv("WEBHOOK_DATABASE_PATH", "data/webhook.db"))


class Notification(BaseModel):
    model_config = ConfigDict(extra="allow")
    alert_id: str
    machine_id: str
    failure_probability: float


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/webhook")
def receive(value: Notification):
    payload = value.model_dump()
    payload.update(id=value.alert_id, timestamp=utcnow(), received=True)
    db.write("alerts", [payload])
    return {"received": True, "alert_id": value.alert_id}


@app.get("/deliveries")
def deliveries():
    return db.rows("alerts", limit=1000)
