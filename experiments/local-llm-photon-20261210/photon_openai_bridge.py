#!/usr/bin/env python3
"""Persistent + SSE-capable OpenAI-compatible HTTP bridge for PHOTON-Rebuilt (Shino Engine)."""

import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PHOTON_DIR = os.environ.get("PHOTON_DIR", "/media/flux/Strage/LOCAL-LLM/src/PHOTON-Rebuilt")
PHOTON_PY = os.environ.get("PHOTON_PY", "/media/flux/Strage/LOCAL-LLM/src/photon-venv/bin/python")
PHOTON_MODEL = os.environ.get(
    "PHOTON_MODEL",
    "/media/flux/Strage/LOCAL-LLM/models/qwen3-4b-photon/Qwen3-4B-Instruct-2507-Q4_K_M.photon",
)
MODEL_ID = os.environ.get("PHOTON_MODEL_ID", "qwen3-4b-photon")
HOST = os.environ.get("PHOTON_HOST", "127.0.0.1")
PORT = int(os.environ.get("PHOTON_PORT", "18084"))


class PersistentShino:
    def __init__(self):
        self.lock = threading.Lock()
        self.proc = subprocess.Popen(
            [PHOTON_PY, "-u", "photon.py", "chat", PHOTON_MODEL, "--max-tokens", "256"],
            cwd=PHOTON_DIR,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        self._wait_for_prompt()

    def _wait_for_prompt(self) -> str:
        buf = []
        while True:
            ch = self.proc.stdout.read(1)
            if not ch:
                break
            buf.append(ch)
            tail = "".join(buf[-5:])
            if tail.endswith("You> "):
                return "".join(buf[:-5]).strip()
        return "".join(buf).strip()

    def generate(self, prompt: str) -> str:
        one_line = prompt.replace("\n", " ").strip()
        with self.lock:
            self.proc.stdin.write(one_line + "\n")
            self.proc.stdin.flush()
            return self._wait_for_prompt()


SHINO = PersistentShino()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write(f"[photon-bridge] {fmt % args}\n")

    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/v1/models":
            self._send_json(
                200,
                {
                    "object": "list",
                    "data": [
                        {
                            "id": MODEL_ID,
                            "object": "model",
                            "created": int(time.time()),
                            "owned_by": "photon-rebuilt",
                        }
                    ],
                },
            )
            return
        if self.path == "/health":
            self._send_json(200, {"status": "ok", "model": MODEL_ID})
            return
        self._send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self._send_json(404, {"error": "not found"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        req = json.loads(self.rfile.read(length).decode("utf-8"))
        stream = bool(req.get("stream", False))
        messages = req.get("messages", [])
        last_user = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                c = m.get("content", "")
                if isinstance(c, list):
                    c = "\n".join(x.get("text", "") for x in c if isinstance(x, dict))
                last_user = str(c)
                break
        reply = SHINO.generate(last_user)
        cid = f"chatcmpl-photon-{int(time.time())}"
        created = int(time.time())

        if stream:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            chunk1 = {
                "id": cid,
                "object": "chat.completion.chunk",
                "created": created,
                "model": MODEL_ID,
                "choices": [{"index": 0, "delta": {"role": "assistant", "content": reply}, "finish_reason": None}],
            }
            chunk2 = {
                "id": cid,
                "object": "chat.completion.chunk",
                "created": created,
                "model": MODEL_ID,
                "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            }
            self.wfile.write(f"data: {json.dumps(chunk1, ensure_ascii=False)}\n\n".encode("utf-8"))
            self.wfile.write(f"data: {json.dumps(chunk2, ensure_ascii=False)}\n\n".encode("utf-8"))
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
            return

        self._send_json(
            200,
            {
                "id": cid,
                "object": "chat.completion",
                "created": created,
                "model": MODEL_ID,
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": reply},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            },
        )


if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    sys.stderr.write(f"[photon-bridge] persistent SSE bridge listening on http://{HOST}:{PORT} ({MODEL_ID})\n")
    server.serve_forever()
