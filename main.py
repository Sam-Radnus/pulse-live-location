import json
import logging

import redis.asyncio as redis
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from config import REDIS_HOST, REDIS_PORT, REDIS_DATA_DB
from models import Message

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

REDIS_GEO_KEY = "vehicle:locations"

app = FastAPI()

redis_pool = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DATA_DB, decode_responses=True)


@app.get("/health")
async def health():
    try:
        await redis_pool.ping()
        redis_status = "up"
    except Exception:
        redis_status = "down"
    return {"status": "ok", "redis": redis_status}


@app.websocket("/ws/set_current_location")
async def set_current_location(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
                message = Message(**data)
            except (json.JSONDecodeError, ValidationError) as e:
                await websocket.send_json({"status": "error", "detail": str(e)})
                continue

            logger.info(
                "received message_id=%s vehicle=%s plate=%s driver=%s "
                "lat=%.6f long=%.6f time=%s",
                message.message_id,
                message.vehicle_info.vehicle_id,
                message.vehicle_info.number_plate,
                message.driver_id,
                message.lat,
                message.long,
                message.time,
            )

            try:
                await redis_pool.hset(
                    f"driver:{message.driver_id}",
                    mapping={
                        "message_id": message.message_id,
                        "lat": str(message.lat),
                        "long": str(message.long),
                        "time": str(message.time),
                        "vehicle_id": message.vehicle_info.vehicle_id,
                        "number_plate": message.vehicle_info.number_plate,
                        "vehicle_name": message.vehicle_info.vehicle_name,
                    },
                )
            except redis.RedisError as e:
                logger.error("Redis error: %s", e)
                await websocket.send_json({"status": "error", "detail": str(e)})
                continue

            await websocket.send_json({
                "status": "ok",
                "message_id": message.message_id,
            })
    except WebSocketDisconnect:
        logger.info("Client disconnected")


@app.on_event("shutdown")
async def shutdown():
    await redis_pool.aclose()
