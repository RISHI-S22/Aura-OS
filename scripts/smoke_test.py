import json
import urllib.request

BASE_URL = "http://127.0.0.1:8000"

def check(path: str, payload: dict | None = None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(f"{BASE_URL}{path}", data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))

if __name__ == "__main__":
    print("Health:", check("/api/v1/health"))
    print("Models:", check("/api/v1/models"))
    print("Capabilities:", check("/api/v1/capabilities"))
    print("Dry-Run Code Task:", check("/api/v1/commands", {"command": "Write a Python script for Fibonacci", "live_mode": False}))
