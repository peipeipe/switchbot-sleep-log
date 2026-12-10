#!/usr/bin/env python3
"""SwitchBot OpenAPI v1.1 helper (stdlib only).

Credentials are read from ~/.switchbotrc (KEY=VALUE lines) or environment:
  SWITCHBOT_TOKEN=...
  SWITCHBOT_SECRET=...
The token/secret never leave this machine except as the Authorization
header and HMAC signature to api.switch-bot.com.

Usage:
  switchbot.py devices            # list devices (id, name, type)
  switchbot.py status <deviceId>  # raw status JSON for one device
  switchbot.py log [csv_path]     # append one row per sensor to CSV
                                  # default: ~/switchbot_log.csv
"""
import base64
import csv
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.request
import uuid
from datetime import datetime, timezone, timedelta

BASE = "https://api.switch-bot.com/v1.1"
JST = timezone(timedelta(hours=9))


def load_credentials():
    token = os.environ.get("SWITCHBOT_TOKEN")
    secret = os.environ.get("SWITCHBOT_SECRET")
    if token and secret:
        return token, secret
    path = os.path.expanduser("~/.switchbotrc")
    values = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    token = token or values.get("SWITCHBOT_TOKEN")
    secret = secret or values.get("SWITCHBOT_SECRET")
    if not token or not secret:
        sys.exit("SWITCHBOT_TOKEN / SWITCHBOT_SECRET not found in env or ~/.switchbotrc")
    return token, secret


def api_get(path):
    token, secret = load_credentials()
    t = str(int(time.time() * 1000))
    nonce = str(uuid.uuid4())
    sign = base64.b64encode(
        hmac.new(secret.encode(), f"{token}{t}{nonce}".encode(), hashlib.sha256).digest()
    ).decode()
    req = urllib.request.Request(
        BASE + path,
        headers={
            "Authorization": token,
            "sign": sign,
            "t": t,
            "nonce": nonce,
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("statusCode") != 100:
        sys.exit(f"SwitchBot API error: {json.dumps(data, ensure_ascii=False)}")
    return data["body"]


def cmd_devices():
    body = api_get("/devices")
    for d in body.get("deviceList", []):
        print(f"{d['deviceId']}\t{d.get('deviceType','')}\t{d.get('deviceName','')}")
    for d in body.get("infraredRemoteList", []):
        print(f"{d['deviceId']}\tIR:{d.get('remoteType','')}\t{d.get('deviceName','')}")


def cmd_status(device_id):
    print(json.dumps(api_get(f"/devices/{device_id}/status"), ensure_ascii=False, indent=2))


SENSOR_FIELDS = ["temperature", "humidity", "co2", "battery"]


def cmd_log(csv_path):
    body = api_get("/devices")
    now = datetime.now(JST).isoformat(timespec="seconds")
    rows = []
    for d in body.get("deviceList", []):
        try:
            status = api_get(f"/devices/{d['deviceId']}/status")
        except SystemExit:
            continue
        if "temperature" not in status:
            continue
        lowered = {k.lower(): v for k, v in status.items()}
        row = {
            "timestamp_jst": now,
            "device_id": d["deviceId"],
            "device_name": d.get("deviceName", ""),
            "device_type": d.get("deviceType", ""),
        }
        for field in SENSOR_FIELDS:
            row[field] = lowered.get(field, "")
        rows.append(row)
    if not rows:
        sys.exit("no sensor devices found")
    fieldnames = ["timestamp_jst", "device_id", "device_name", "device_type"] + SENSOR_FIELDS
    parent = os.path.dirname(os.path.abspath(csv_path))
    os.makedirs(parent, exist_ok=True)
    exists = os.path.exists(csv_path)
    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not exists:
            writer.writeheader()
        writer.writerows(rows)
    for r in rows:
        print(r)


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    if args[0] == "devices":
        cmd_devices()
    elif args[0] == "status" and len(args) == 2:
        cmd_status(args[1])
    elif args[0] == "log":
        cmd_log(args[1] if len(args) > 1 else os.path.expanduser("~/switchbot_log.csv"))
    else:
        sys.exit(__doc__)
