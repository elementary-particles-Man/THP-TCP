"""Hash-chained JSONL audit log with no prompt/body persistence by default."""

import hashlib
import json
import time
from pathlib import Path
from typing import Any


class AuditLog:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._sequence, self._previous = self._load_tail()

    def _load_tail(self) -> tuple[int, str]:
        if not self.path.exists():
            return 0, "0" * 64
        last: dict[str, Any] | None = None
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line:
                last = json.loads(line)
        if not last:
            return 0, "0" * 64
        return int(last["sequence"]) + 1, str(last["event_hash"])

    def append(self, kind: str, payload: dict[str, Any]) -> str:
        event = {
            "sequence": self._sequence,
            "time_ns": time.time_ns(),
            "kind": kind,
            "payload": payload,
            "previous_hash": self._previous,
        }
        encoded = json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        digest = hashlib.sha256(encoded).hexdigest()
        event["event_hash"] = digest
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
        self._sequence += 1
        self._previous = digest
        return digest

    def verify(self) -> bool:
        previous = "0" * 64
        expected_sequence = 0
        for line in self.path.read_text(encoding="utf-8").splitlines():
            event = json.loads(line)
            digest = event.pop("event_hash")
            if event["sequence"] != expected_sequence or event["previous_hash"] != previous:
                return False
            encoded = json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
            if hashlib.sha256(encoded).hexdigest() != digest:
                return False
            previous = digest
            expected_sequence += 1
        return True

