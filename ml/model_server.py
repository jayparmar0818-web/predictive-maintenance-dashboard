"""Dedicated internal model service. Bind localhost during local development."""

import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from ml.inference import Predictor

predictor = None
lock = asyncio.Lock()


@asynccontextmanager
async def lifespan(app):
    global predictor
    predictor = Predictor()
    yield


app = FastAPI(title="Predictive Maintenance Model Service", lifespan=lifespan)


class Batch(BaseModel):
    events: list[dict] = Field(min_length=1, max_length=1000)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/readiness")
def readiness():
    if predictor is None or not predictor.ready:
        raise HTTPException(503, "Trained model unavailable")
    return {
        "ready": True,
        "model_version": predictor.bundle["metadata"]["model_version"],
        "inference_failures": predictor.failures,
        "average_inference_latency_ms": predictor.total_latency_ms / max(1, predictor.requests),
    }


@app.post("/predict")
async def predict(batch: Batch):
    if predictor is None or not predictor.ready:
        raise HTTPException(503, "Trained model unavailable")
    async with lock:
        try:
            predictions = await asyncio.to_thread(predictor.predict, batch.events)
        except Exception as exc:
            predictor.failures += len(batch.events)
            raise HTTPException(503, "Model inference failed") from exc
    return {"predictions": predictions, "model_version": predictor.bundle["metadata"]["model_version"]}


@app.get("/metadata")
def metadata():
    if predictor is None or not predictor.ready:
        raise HTTPException(503, "Trained model unavailable")
    return predictor.bundle["metadata"]
