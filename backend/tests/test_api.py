import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
import main  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "HISTORY_FILE", tmp_path / "history.csv")
    monkeypatch.setattr(main, "MQTT_BROKER", "")
    main.state.update({name: None for name in main.FIELDS})
    with TestClient(main.app) as c:
        yield c


def test_measure_reaches_dashboard_and_history(client):
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["data"]["temperature"] is None
        client.post("/api/measures", json={"temperature": 34.5, "mass": 21.2})
        assert ws.receive_json() == {"type": "sensor_update", "data": {"temperature": 34.5, "mass": 21.2}}
    row = client.get("/api/history").json()[0]
    assert row["mass"] == 21.2
    assert row["humidity"] is None


def test_detections(client):
    client.post("/api/detections", json={"bee_count": 12, "hornet_count": 1})
    assert client.get("/api/history").json()[0]["hornet_count"] == 1


def test_out_of_range_is_rejected(client):
    assert client.post("/api/measures", json={"temperature": 300}).status_code == 422
    assert client.get("/api/history").json() == []


def test_message_without_measures_is_ignored():
    assert main.decode_ttn({}) == {}


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js absent")
def test_frame_from_firmware_to_backend():
    """La trame du firmware, passée par le décodeur TTN, donne les bons champs."""
    frame = struct.pack("<5f", 34.56, 21.25, -3.5, 61.2, 843.0)
    script = (
        f"const {{decodeUplink}} = require({json.dumps(str(ROOT / 'firmware/ttn/decoder.js'))});"
        f"console.log(JSON.stringify(decodeUplink({{fPort: 1, bytes: {list(frame)}}}).data))"
    )
    decoded = json.loads(subprocess.check_output(["node", "-e", script]))
    assert decoded["temperature2"] == -3.5
    assert main.decode_ttn({"uplink_message": {"decoded_payload": decoded}}) == {
        "temperature": 34.56, "humidity": 61.2, "mass": 21.25, "luminosity": 843.0,
    }
