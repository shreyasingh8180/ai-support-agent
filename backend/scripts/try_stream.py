"""Watch the stream in your terminal.
Run (server must be running):  python scripts/try_stream.py meera@example.com "Where is my order 3?"
"""
import sys

import httpx

BASE = "http://127.0.0.1:8000"
email, message = sys.argv[1], sys.argv[2]
password = sys.argv[3] if len(sys.argv) > 3 else "demo1234"

login = httpx.post(f"{BASE}/auth/login", data={"username": email, "password": password})
login.raise_for_status()
headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

with httpx.stream("POST", f"{BASE}/chat/stream", json={"message": message}, headers=headers, timeout=60) as r:
    r.raise_for_status()
    for line in r.iter_lines():
        if line.startswith("event:"):
            print(f"\n[{line[6:].strip()}] ", end="")
        elif line.startswith("data:"):
            print(line[5:].strip(), end="", flush=True)
print()
