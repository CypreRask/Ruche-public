"""Envoie des mesures simulées à l'API, pour essayer le tableau de bord sans ruche.

    python simulate.py                 une mesure toutes les 2 s
    python simulate.py --fill 48       remplit d'abord l'historique sur 48 h
"""

import argparse
import csv
import json
import math
import random
import time
import urllib.request
from datetime import datetime, timedelta

from main import FIELDS, HISTORY_FILE


def measures(when: datetime) -> dict:
    hour = when.hour + when.minute / 60
    sun = max(0.0, math.sin((hour - 6) * math.pi / 14)) if 6 <= hour <= 20 else 0.0
    warmth = math.sin((hour - 9) * math.pi / 12)
    return {
        "temperature": round(17.5 + 7.5 * warmth + random.gauss(0, 0.2), 2),
        "humidity": round(60 - 18 * warmth + random.gauss(0, 0.8), 2),
        "mass": round(20 + 0.35 * sun + random.gauss(0, 0.02), 2),
        "luminosity": round(1000 * sun),
    }


def fill(hours: int) -> None:
    now = datetime.now()
    with HISTORY_FILE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp", *FIELDS])
        for i in range(hours * 6, 0, -1):
            when = now - timedelta(minutes=10 * i)
            row = measures(when)
            writer.writerow([when.isoformat(timespec="seconds"), *(row.get(k, "") for k in FIELDS)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:2000/api/measures")
    parser.add_argument("--fill", type=int, default=0, metavar="HEURES")
    args = parser.parse_args()
    if args.fill:
        fill(args.fill)
    while True:
        body = json.dumps(measures(datetime.now())).encode()
        request = urllib.request.Request(args.url, body, {"Content-Type": "application/json"})
        urllib.request.urlopen(request, timeout=5)
        time.sleep(2)
