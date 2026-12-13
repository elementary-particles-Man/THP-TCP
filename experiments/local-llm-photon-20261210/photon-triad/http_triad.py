"""Run the existing THP-TCP triad harness against already-running HTTP workers.

This adapter owns no model process.  It reuses PhotonTriad's bootstrap,
dictionary, admission, UPDATE parsing, and transcript logic while routing only
the inference call to an existing OpenAI-compatible localhost endpoint.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import photon_triad as triad_module
from photon_triad import PhotonTriad, load_config


class HttpPeer:
    """Non-owning adapter for one already-running local worker."""

    def __init__(self, spec: Any, *, autonomous: bool = False, prefill_update_tag: bool = False) -> None:
        del autonomous, prefill_update_tag
        if spec.native_port is None:
            raise ValueError(f"{spec.peer_id}: native_port is required for HTTP adapter")
        self.spec = spec
        self.base_url = f"http://127.0.0.1:{spec.native_port}"
        raw_log = os.environ.get("THP_HTTP_TRIAD_RAW_LOG")
        self.raw_log = Path(raw_log) if raw_log else None

    def start(self) -> None:
        with urllib.request.urlopen(self.base_url + "/health", timeout=5) as response:
            status = json.loads(response.read().decode("utf-8"))
        if response.status != 200 or status.get("status") not in {"ready", "ok"}:
            raise RuntimeError(f"{self.spec.peer_id}: endpoint is not ready: {status}")
        if status.get("backend") not in {None, "photon"}:
            raise RuntimeError(f"{self.spec.peer_id}: endpoint is not PHOTON: {status}")

    def ask(self, messages: list[dict[str, str]]) -> str:
        body = json.dumps(
            {
                "model": self.spec.peer_id,
                "messages": messages,
                "max_tokens": self.spec.max_tokens,
                "temperature": 0,
                "top_p": 1,
                "seed": 42,
                "response_starts": ['{"issue":"'],
                "stream": False,
            },
            ensure_ascii=False,
        ).encode("utf-8")
        request = urllib.request.Request(
            self.base_url + "/v1/chat/completions",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                value = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")[-1000:]
            raise RuntimeError(f"{self.spec.peer_id}: HTTP {error.code}: {detail}") from error
        if not isinstance(value, dict):
            raise RuntimeError(f"{self.spec.peer_id}: response is not an object")
        try:
            content = value["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise RuntimeError(f"{self.spec.peer_id}: response has no assistant content") from error
        content = str(content)
        if self.raw_log is not None:
            self.raw_log.parent.mkdir(parents=True, exist_ok=True)
            with self.raw_log.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps({"peer": self.spec.peer_id, "content": content}, ensure_ascii=False) + "\n")
        return content

    def stop(self) -> None:
        # The adapter never owns or stops shared workers.
        return None


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: http_triad.py CONFIG")
    config_path = Path(sys.argv[1]).resolve()
    triad_module.PeerProcess = HttpPeer
    result = PhotonTriad(load_config(config_path), config_path=config_path).run()
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0 if result.get("turns", 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
