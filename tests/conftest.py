import io
import json
import os
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_TMP = tempfile.mkdtemp(prefix="labelsmith_test_")
os.environ["DATA_DIR"] = _TMP
os.environ["AI_BACKEND"] = "mock"


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Client:
    def __init__(self, base):
        self.base = base

    def req(self, method, path, data=None, raw=None, headers=None):
        h = dict(headers or {})
        if data is not None:
            raw = json.dumps(data).encode()
            h["Content-Type"] = "application/json"
        r = urllib.request.Request(self.base + path, data=raw, method=method, headers=h)
        try:
            with urllib.request.urlopen(r, timeout=60) as resp:
                return resp.status, resp.read(), resp.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers

    def json(self, method, path, data=None):
        code, b, _ = self.req(method, path, data)
        return code, (json.loads(b) if b else None)

    def upload(self, pid, files):
        boundary = uuid.uuid4().hex
        buf = io.BytesIO()
        for name, content in files:
            buf.write(f"--{boundary}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"{name}\"\r\n"
                      f"Content-Type: application/octet-stream\r\n\r\n".encode())
            buf.write(content)
            buf.write(b"\r\n")
        buf.write(f"--{boundary}--\r\n".encode())
        code, b, _ = self.req("POST", f"/api/projects/{pid}/images", raw=buf.getvalue(),
                              headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        return code, json.loads(b)


@pytest.fixture(scope="session")
def client():
    import uvicorn
    from app.server import app
    from app.ai.service import get_service

    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    c = Client(f"http://127.0.0.1:{port}")
    for _ in range(100):
        try:
            if c.json("GET", "/api/health")[0] == 200 and get_service().state == "ready":
                break
        except Exception:
            pass
        time.sleep(0.1)
    yield c
    server.should_exit = True
