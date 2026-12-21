"""API SmartHive : reçoit les mesures de la ruche et les comptages vidéo,
les enregistre dans un CSV et les diffuse au tableau de bord par WebSocket."""

import asyncio
import csv
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

import paho.mqtt.client as mqtt
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

log = logging.getLogger("smarthive")

MQTT_BROKER = os.getenv("MQTT_BROKER", "")
MQTT_PORT = int(os.getenv("MQTT_PORT", "443"))
MQTT_USER = os.getenv("MQTT_USER", "")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD", "")
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "")
HISTORY_FILE = Path(os.getenv("HISTORY_FILE", "history.csv"))
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:2001").split(",")

FIELDS = ["temperature", "humidity", "mass", "luminosity", "bee_count", "hornet_count"]

# Champs du décodeur TTN (firmware/ttn/decoder.js) -> champs de l'API.
TTN_FIELDS = {
    "temperature1": "temperature",
    "humd": "humidity",
    "masse": "mass",
    "lum": "luminosity",
}

# Une mesure jamais reçue reste à None : elle n'est pas remplacée par zéro.
state: dict[str, float | int | None] = {name: None for name in FIELDS}


class Measures(BaseModel):
    temperature: float | None = Field(None, ge=-40, le=80, description="°C")
    humidity: float | None = Field(None, ge=0, le=100, description="%")
    mass: float | None = Field(None, ge=-5, le=200, description="kg")
    luminosity: float | None = Field(None, ge=0)


class Detections(BaseModel):
    bee_count: int = Field(..., ge=0)
    hornet_count: int = Field(..., ge=0)


def save_state() -> None:
    is_new = not HISTORY_FILE.exists()
    with HISTORY_FILE.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(["timestamp", *FIELDS])
        writer.writerow([datetime.now().isoformat(timespec="seconds"), *(state[k] for k in FIELDS)])


def read_history(limit: int) -> list[dict]:
    if not HISTORY_FILE.exists():
        return []
    with HISTORY_FILE.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))[-limit:]
    return [
        {"timestamp": r["timestamp"], **{k: float(r[k]) if r.get(k) else None for k in FIELDS}}
        for r in rows
    ]


def decode_ttn(payload: dict) -> dict:
    """Extrait les mesures d'un message « uplink » de The Things Network."""
    decoded = payload.get("uplink_message", {}).get("decoded_payload", {})
    return {ours: float(decoded[ttn]) for ttn, ours in TTN_FIELDS.items() if ttn in decoded}


class Clients:
    def __init__(self) -> None:
        self.sockets: list[WebSocket] = []

    async def broadcast(self, kind: str, data: dict) -> None:
        message = json.dumps({"type": kind, "data": data})
        for ws in list(self.sockets):
            try:
                await ws.send_text(message)
            except Exception:
                self.sockets.remove(ws)


clients = Clients()


async def update(kind: str, values: dict) -> None:
    state.update(values)
    save_state()
    await clients.broadcast(kind, values)


def start_mqtt(loop: asyncio.AbstractEventLoop) -> mqtt.Client:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, transport="websockets")

    def on_connect(c, _userdata, _flags, reason, _properties):
        log.info("MQTT : %s", reason)
        c.subscribe(MQTT_TOPIC)

    def on_message(_client, _userdata, msg):
        try:
            values = decode_ttn(json.loads(msg.payload))
        except (ValueError, TypeError, AttributeError) as error:
            log.warning("Message MQTT ignoré : %s", error)
            return
        if values:
            asyncio.run_coroutine_threadsafe(update("sensor_update", values), loop)

    client.on_connect = on_connect
    client.on_message = on_message
    client.username_pw_set(MQTT_USER, MQTT_PASSWORD)
    client.ws_set_options(path="/ws")
    client.tls_set()
    client.connect_async(MQTT_BROKER, MQTT_PORT)
    client.loop_start()
    return client


@asynccontextmanager
async def lifespan(_app: FastAPI):
    client = start_mqtt(asyncio.get_running_loop()) if MQTT_BROKER else None
    if client is None:
        log.warning("MQTT_BROKER non défini : seules les routes HTTP alimentent l'API.")
    yield
    if client:
        client.disconnect()
        client.loop_stop()


app = FastAPI(title="SmartHive", version="2.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])


@app.post("/api/measures")
async def post_measures(measures: Measures) -> dict:
    values = measures.model_dump(exclude_none=True)
    await update("sensor_update", values)
    return values


@app.post("/api/detections")
async def post_detections(detections: Detections) -> dict:
    values = detections.model_dump()
    await update("detection_update", values)
    return values


@app.get("/api/history")
async def get_history(limit: int = 2000) -> list[dict]:
    return read_history(limit)


@app.websocket("/ws")
async def websocket(ws: WebSocket) -> None:
    await ws.accept()
    clients.sockets.append(ws)
    await ws.send_text(json.dumps({"type": "init", "data": state}))
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        if ws in clients.sockets:
            clients.sockets.remove(ws)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    uvicorn.run(app, host="0.0.0.0", port=2000)
