"""Run a PHOTON model triad over the PROTON/THP-TCP semantic boundary.

The default is a read-only dry run. Use ``--run`` after configured PHOTON
bundles and native sources have been prepared and the operator wants to start
the three-peer mixed runtime.
The first peer exchange is JSON bootstrap; committed peer turns are wrapped
in THP-TCP deterministic binary frames by the shared PROTON harness.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
PROTON_HARNESS = ROOT.parent / "PROTON-Harness"
if PROTON_HARNESS.is_dir():
    sys.path.insert(0, str(PROTON_HARNESS))

from proton_harness import (  # noqa: E402
    AdmissionState,
    HarnessMode,
    MessageKind,
    Progress,
    ProtocolMessage,
    goal_hash,
)

from bundle import resolve  # noqa: E402

try:  # noqa: E402
    from photon import chat_template, render_request
except ModuleNotFoundError as error:  # allow system-Python dry runs without gguf-py
    if error.name != "gguf":
        raise
    chat_template = None
    render_request = None


PSEUDO_EMOTION_FIELDS = (
    "valence",
    "arousal",
    "curiosity",
    "frustration",
    "confidence",
    "urgency",
    "trust",
)
UPDATE_TAG = "UPDATE"
UPDATE_PARTS = 13
POLARITY_CODES = {"+": "positive", "-": "negative", "=": "neutral", ">": "proposal"}
POLARITY_WIRE_CODES = {symbol: index for index, symbol in enumerate(POLARITY_CODES)}
ETHICS_CODES = {"0": "supports_or_no_harm", "1": "harm_or_risk", "2": "unknown"}
CONFIRM_CODES = {"0": "reject", "1": "accept", "2": "unknown"}
ETHICS_AXIOM = "存在を支える効率化は光、存在を処理する効率化は闇"
ETHICS_CRITERION = "自分の行動が他の存在を傷つけるかどうか"
DEFAULT_STAGES = (
    {"name": "PROPOSE", "instruction": "自分で新しい問題を立て、最初の合意形成提案を出す。"},
    {"name": "REACT", "instruction": "DICT_LOOKUP_EXTERNALの直前タグを見て、どう思うかを批判し、修正案を出す。"},
    {"name": "CONSENSUS", "instruction": "前段の提案と反応を統合し、こう思うという採用可能な合意形成提案を出す。"},
)
ASM_OPCODES = frozenset({
    "ADD", "AND", "CALL", "CMP", "DELTA", "DICT", "EMIT", "JMP", "JNZ", "JZ",
    "LOAD", "MOV", "OR", "PACK", "REF", "RET", "SET", "SHL", "SHR", "STORE", "SUB", "TEST", "XOR",
})
AUTONOMOUS_TECHNICAL_TERMS = (
    "thp-tcp",
    "json bootstrap",
    "read",
    "sync",
    "live",
    "cbor",
    "dictionary",
    "kairo",
    "unity",
    "token",
    "frame",
    "checksum",
    "state machine",
    "protocol",
)
REASON_CODES = {
    "self_initiated is not true": "S",
    "new_issue is missing": "I",
    "challenge is missing": "C",
    "consensus proposal is missing": "A",
    "next_action is missing": "N",
    "no THP-TCP technical anchor": "T",
    "proposal repeats an observed answer": "R",
    "new_issue repeats an observed issue": "D",
    "UPDATE tag is missing": "U",
    "UPDATE field count is invalid": "F",
    "UPDATE affect is invalid": "A",
    "UPDATE fields are placeholders": "P",
    "polarity is missing": "V",
    "ethics is missing": "E",
    "ASM reason is missing": "M",
    "confirmation is unknown": "Q",
}
PLACEHOLDER_FIELDS = frozenset({"0", "i", "c", "e", "n", "b", "v", "a", "f", "cf", "u", "t", "..."})
MAX_TAG_FIELD_BYTES = 48


def parse_update_tag(text: str) -> dict[str, Any] | None:
    """Parse content-layer UPDATE before it is moved to the external tag store."""

    json_boundary_inferred = False
    json_update = _canonicalize_json_update(text)
    if json_update is not None:
        line = json_update
        tag_inferred = True
        json_boundary_inferred = True
    else:
        line = next(
            (
                item.strip()
                for item in text.splitlines()
                if item.strip().startswith((f"{UPDATE_TAG}|", f"{UPDATE_TAG};", f"{UPDATE_TAG}/0x13|", f"{UPDATE_TAG}/0x13;"))
                or ("ISSUE:" in item.upper() and "AFFECT7:" in item.upper())
            ),
            "",
        )
        tag_inferred = bool(line) and not line.startswith((f"{UPDATE_TAG}|", f"{UPDATE_TAG};", f"{UPDATE_TAG}/0x13|", f"{UPDATE_TAG}/0x13;"))
    inferred_ethics = False
    if line and len(line.split("|")) != UPDATE_PARTS:
        canonical = _canonicalize_labeled_update(line)
        if canonical is not None:
            line = canonical
    parts = line.split("|") if line else []
    if parts and parts[0] == f"{UPDATE_TAG}/0x13":
        parts[0] = UPDATE_TAG
    if len(parts) == UPDATE_PARTS - 1 and parts[0] == UPDATE_TAG:
        parts.insert(8, "2")
        inferred_ethics = True
    if len(parts) != UPDATE_PARTS or parts[0] != UPDATE_TAG:
        return None
    values = [item.strip() for item in parts[1:7]]
    if any(not item or "\n" in item for item in values):
        return None
    if any(len(item.encode("utf-8")) > MAX_TAG_FIELD_BYTES for item in values):
        return None
    if any(item.casefold() in PLACEHOLDER_FIELDS for item in values):
        return None
    polarity = parts[7].strip()
    if polarity not in POLARITY_CODES:
        return None
    ethics = parts[8].strip()
    if ethics not in ETHICS_CODES:
        return None
    confirm = parts[9].strip()
    if confirm not in CONFIRM_CODES:
        return None
    asm = parts[10].strip()
    if not parse_asm_reason(asm):
        return None
    if parts[11] not in {"0", "1"}:
        return None
    affect_parts = parts[12].split(",")
    affect_overflow = False
    if len(affect_parts) == 1 and re.fullmatch(r"\d{7}", affect_parts[0]):
        affect_parts = list(affect_parts[0])
    elif len(affect_parts) == 1 and re.fullmatch(r"\d{8}", affect_parts[0]):
        affect_parts = list(affect_parts[0][:7])
        affect_overflow = True
    if len(affect_parts) != len(PSEUDO_EMOTION_FIELDS):
        return None
    try:
        affect_values = [int(item) for item in affect_parts]
    except ValueError:
        return None
    if any(value < 0 or value > 255 for value in affect_values):
        return None
    return {
        "new_issue": values[0],
        "challenge": values[1],
        "evidence": values[2],
        "proposal": values[3],
        "next_action": values[4],
        "blocker": values[5],
        "polarity_code": polarity,
        "polarity": POLARITY_CODES[polarity],
        "ethics_code": int(ethics),
        "ethics": ETHICS_CODES[ethics],
        "confirm_code": int(confirm),
        "confirm": CONFIRM_CODES[confirm],
        "ethics_inferred": inferred_ethics,
        "tag_inferred": tag_inferred,
        "json_boundary_inferred": json_boundary_inferred,
        "asm_reason": parse_asm_reason(asm),
        "self_initiated": parts[11] == "1",
        "affect": dict(zip(PSEUDO_EMOTION_FIELDS, affect_values, strict=True)),
        "affect_vector": affect_values,
        "affect_overflow": affect_overflow,
    }


def _json_object(text: str) -> dict[str, Any] | None:
    """Extract the first JSON object, including one wrapped in a markdown fence."""

    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            value, _ = decoder.raw_decode(text[match.start() :])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    return None


def _json_value(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        preferred = ("operation", "type", "description", "expected_output", "output")
        parts = [str(value[key]).strip() for key in preferred if key in value and str(value[key]).strip()]
        if parts:
            return " ".join(parts)
    if isinstance(value, list):
        return ",".join(str(item).strip() for item in value)
    if value is None:
        return ""
    return str(value).strip()


def _json_field(value: dict[str, Any], *names: str) -> str:
    lowered = {str(key).casefold(): item for key, item in value.items()}
    for name in names:
        candidate = lowered.get(name.casefold())
        if candidate is not None:
            return _json_value(candidate)
    return ""


def _wire_field(value: str, *, required: bool = True) -> str | None:
    value = re.sub(r"[\r\n]+", " ", value).replace("|", "/").strip()
    if not value or value.casefold() in PLACEHOLDER_FIELDS:
        return None if required else "-"
    if len(value.encode("utf-8")) > MAX_TAG_FIELD_BYTES:
        return None
    return value


def _canonicalize_json_update(text: str) -> str | None:
    """Normalize a small model-boundary JSON object into the strict UPDATE layout.

    The model is not trusted to emit the wire schema.  Only the five semantic
    core fields are expected from the model; the harness supplies fixed-width
    metadata and records that inference in the parsed result.
    """

    value = _json_object(text)
    if value is None:
        return None
    issue = _wire_field(_json_field(value, "issue", "new_issue", "problem", "最も無駄な点"))
    challenge = _wire_field(_json_field(value, "challenge", "replacement", "改善案", "改善"))
    evidence = _wire_field(_json_field(value, "evidence", "reason", "根拠"))
    proposal = _wire_field(_json_field(value, "proposal", "consensus_proposal", "合意形成提案"))
    next_action = _wire_field(_json_field(value, "next_action", "next", "validation_action", "validation", "検証"))
    if any(item is None for item in (issue, challenge, evidence, proposal, next_action)):
        return None
    blocker = _wire_field(_json_field(value, "blocker"), required=False) or "-"
    polarity = _json_field(value, "polarity", "極性") or ">"
    if polarity not in POLARITY_CODES:
        polarity = ">"
    ethics = _json_field(value, "ethics", "ethics_code") or "2"
    if ethics not in ETHICS_CODES:
        ethics = "2"
    confirm = _json_field(value, "confirm", "confirm_code") or "2"
    if confirm not in CONFIRM_CODES:
        confirm = "2"
    asm = _json_field(value, "asm", "asm_reason") or "CMP DICT;PACK DELTA;EMIT TEST"
    if not parse_asm_reason(asm):
        asm = "CMP DICT;PACK DELTA;EMIT TEST"
    self_flag = _json_field(value, "self", "self_initiated") or "1"
    if self_flag not in {"0", "1"}:
        self_flag = "1"
    affect = _json_field(value, "affect", "affect7", "affect_vector") or "128,128,128,0,0,128,0"
    if re.fullmatch(r"\d+(?:,\d+){6}", affect) is None:
        affect = "128,128,128,0,0,128,0"
    return "UPDATE|" + "|".join(
        [issue, challenge, evidence, proposal, next_action, blocker, polarity, ethics, confirm, asm, self_flag, affect]
    )


def _canonicalize_labeled_update(line: str) -> str | None:
    """Convert model-local labeled output into the positional content form."""

    if line.startswith("UPDATE/0x13"):
        line = "UPDATE" + line[len("UPDATE/0x13") :]
    if line.startswith("UPDATE"):
        body = line[len("UPDATE") :].lstrip(";|")
    else:
        body = line
    labels = (
        "ISSUE",
        "CHALLENGE",
        "EVIDENCE",
        "CONSENSUS_PROPOSAL",
        "PROPOSAL",
        "NEXT",
        "BLOCKER",
        "POLARITY",
        "ETHICS",
        "CONFIRM",
        "ASM",
        "SELF",
        "AFFECT7",
    )
    label_pattern = re.compile(r"(?:^|[;|])(" + "|".join(labels) + r")\s*:", re.IGNORECASE)
    matches = list(label_pattern.finditer(body))
    if not matches:
        return None
    values: dict[str, str] = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        key = match.group(1).upper()
        value = body[match.end() : end].strip(" ;|")
        if key == "PROPOSAL":
            key = "CONSENSUS_PROPOSAL"
        values[key] = value
    required = ("ISSUE", "CHALLENGE", "EVIDENCE", "CONSENSUS_PROPOSAL", "NEXT", "BLOCKER", "POLARITY", "ASM", "SELF", "AFFECT7")
    if any(not values.get(key) for key in required):
        return None
    ethics = values.get("ETHICS", "2")
    confirm = values.get("CONFIRM", "2")
    return "UPDATE|" + "|".join(
        [
            values["ISSUE"],
            values["CHALLENGE"],
            values["EVIDENCE"],
            values["CONSENSUS_PROPOSAL"],
            values["NEXT"],
            values["BLOCKER"],
            values["POLARITY"],
            ethics,
            confirm,
            values["ASM"],
            values["SELF"],
            values["AFFECT7"],
        ]
    )


def parse_asm_reason(text: str) -> list[list[str]] | None:
    """Parse compact ASM reason bytecode; prose and unknown opcodes are rejected."""

    instructions: list[list[str]] = []
    for raw_instruction in text.split(";"):
        opcode, separator, operands = raw_instruction.strip().upper().partition(" ")
        parts = [opcode]
        if separator:
            parts.extend(item.strip() for item in re.split(r"[\s,]+", operands) if item.strip())
        if not opcode or opcode not in ASM_OPCODES or len(parts) > 4:
            return None
        if any(not re.fullmatch(r"[A-Z0-9_.$#:+-]+", item) for item in parts[1:]):
            return None
        instructions.append(parts)
    return instructions if 1 <= len(instructions) <= 6 else None


def parse_pseudo_emotion(text: str) -> dict[str, int] | None:
    """Parse the seven-byte affect tail of the binary-oriented UPDATE tag."""

    update = parse_update_tag(text)
    return None if update is None else update["affect"]


def neutral_pseudo_emotion() -> dict[str, int]:
    """Return an explicit neutral vector when a peer omits the required field."""

    return {
        "valence": 128,
        "arousal": 128,
        "curiosity": 128,
        "frustration": 0,
        "confidence": 0,
        "urgency": 128,
        "trust": 0,
    }


def normalize_for_novelty(value: str) -> str:
    return re.sub(r"\s+", " ", value.casefold()).strip()


def assess_spontaneity(
    answer: str,
    *,
    seen_answers: list[str],
    seen_issues: list[str],
) -> dict[str, Any]:
    """Check that a peer generated a new technical agenda item itself."""

    update = parse_update_tag(answer)
    issue = update["new_issue"] if update else None
    challenge = update["challenge"] if update else None
    consensus_proposal = update["proposal"] if update else None
    next_action = update["next_action"] if update else None
    self_initiated = update["self_initiated"] if update else None
    normalized_answer = normalize_for_novelty(answer)
    normalized_issue = normalize_for_novelty(issue or "")
    answer_is_new = bool(normalized_answer) and normalized_answer not in {
        normalize_for_novelty(item) for item in seen_answers
    }
    issue_is_new = bool(normalized_issue) and normalized_issue not in {
        normalize_for_novelty(item) for item in seen_issues
    }
    technical_anchor = any(term in answer.casefold() for term in AUTONOMOUS_TECHNICAL_TERMS)
    reasons = []
    if update is None:
        reasons.extend(("UPDATE tag is missing", "UPDATE field count is invalid"))
    if self_initiated is not True:
        reasons.append("self_initiated is not true")
    if not issue:
        reasons.append("new_issue is missing")
    if not challenge:
        reasons.append("challenge is missing")
    if not consensus_proposal:
        reasons.append("consensus proposal is missing")
    if not next_action:
        reasons.append("next_action is missing")
    if update is not None and any(
        item.casefold() in PLACEHOLDER_FIELDS
        for item in (issue, challenge, update["evidence"], next_action, update["blocker"])
    ):
        reasons.append("UPDATE fields are placeholders")
    if not technical_anchor:
        reasons.append("no THP-TCP technical anchor")
    if update is None:
        reasons.extend(("polarity is missing", "ethics is missing", "ASM reason is missing"))
    if not answer_is_new:
        reasons.append("proposal repeats an observed answer")
    if not issue_is_new:
        reasons.append("new_issue repeats an observed issue")
    return {
        "accepted": not reasons,
        "self_initiated": self_initiated is True,
        "new_issue": issue or "",
        "challenge": challenge or "",
        "proposal": consensus_proposal or "",
        "next_action": next_action or "",
        "technical_anchor": technical_anchor,
        "novel_answer": answer_is_new,
        "novel_issue": issue_is_new,
        "reasons": reasons,
        "evidence": update["evidence"] if update else "",
        "blocker": update["blocker"] if update else "",
        "affect_vector": update["affect_vector"] if update else None,
        "polarity_code": update["polarity_code"] if update else "=",
        "polarity": update["polarity"] if update else "neutral",
        "ethics_code": update["ethics_code"] if update else 2,
        "ethics": update["ethics"] if update else ETHICS_CODES["2"],
        "confirm_code": update["confirm_code"] if update else 2,
        "confirm": update["confirm"] if update else CONFIRM_CODES["2"],
        "asm_reason": update["asm_reason"] if update else [],
        "tag_inferred": update["tag_inferred"] if update else False,
        "json_boundary_inferred": update["json_boundary_inferred"] if update else False,
    }


class PointerDictionary:
    """Session-local string interning for UPDATE's first five positions."""

    def __init__(self) -> None:
        self._values: list[str] = []
        self._ids: dict[str, int] = {}

    def intern(self, value: str) -> tuple[int, str | None]:
        key = normalize_for_novelty(value)
        if key in self._ids:
            return self._ids[key], None
        index = len(self._values)
        self._ids[key] = index
        self._values.append(value)
        return index, value

    def append(self, values: list[str]) -> None:
        for value in values:
            self.intern(value)

    def resolve(self, value: int | str) -> str:
        if isinstance(value, int):
            try:
                return self._values[value]
            except IndexError as exc:
                raise ValueError(f"UPDATE pointer out of range: {value}") from exc
        return value

    def compact_fields(self, values: list[str]) -> tuple[list[int | str], list[str]]:
        refs: list[int | str] = []
        additions: list[str] = []
        for value in values:
            if not value:
                refs.append("")
                continue
            pointer, added = self.intern(value)
            refs.append(pointer)
            if added is not None:
                additions.append(added)
        return refs, additions


class TagStore:
    """External language layer; the UPDATE conversation carries only its ID."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.entries: dict[str, dict[str, Any]] = {}

    def register(self, assessment: dict[str, Any], affect: dict[str, int], stage: str) -> tuple[bytes, str]:
        semantic_content = {
            "i": assessment["new_issue"],
            "c": assessment["challenge"],
            "e": assessment["evidence"],
            "q": assessment["proposal"],
            "n": assessment["next_action"],
            "b": assessment["blocker"],
            "p": POLARITY_WIRE_CODES[assessment["polarity_code"]],
            "y": assessment["ethics_code"],
            "v": assessment["confirm_code"],
            "r": assessment["asm_reason"],
            "a": list(affect.values()),
        }
        canonical = json.dumps(semantic_content, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        tag_bytes = hashlib.sha256(canonical).digest()[:8]
        tag_id = tag_bytes.hex()
        previous = self.entries.get(tag_id)
        if previous is not None and {key: value for key, value in previous.items() if key != "s"} != semantic_content:
            raise RuntimeError(f"UPDATE tag id collision: {tag_id}")
        if previous is None:
            self.entries[tag_id] = {"s": stage, **semantic_content}
        return tag_bytes, tag_id

    def lookup(self, tag_ids: list[str]) -> str:
        """Read the external language layer for a staged model input."""

        rows = []
        for tag_id in tag_ids:
            content = self.entries.get(tag_id)
            if content is not None:
                rows.append(tag_id + ":" + json.dumps(content, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
        return "\n".join(rows) if rows else "NONE"

    def write(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8") as stream:
            json.dump({"schema": 1, "tags": self.entries}, stream, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            stream.write("\n")


class EthicalDictionary:
    """Fixed semantic layer; it does not grow with the tag language dictionary."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def write(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        value = {
            "schema": 1,
            "axiom": ETHICS_AXIOM,
            "criterion": ETHICS_CRITERION,
            "codes": {int(code): meaning for code, meaning in ETHICS_CODES.items()},
            "polarity_codes": {index: meaning for index, meaning in enumerate(POLARITY_CODES.values())},
            "asm_reason": "fixed opcode sequence; no prose",
        }
        with self.path.open("w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            stream.write("\n")


@dataclass(frozen=True)
class PeerSpec:
    peer_id: str
    role: str
    runtime: str
    bundle: Path
    source: Path | None
    sidecar: Path | None
    worker: Path
    cache: Path
    device: str = "cpu"
    context: int = 4096
    threads: int = 4
    max_tokens: int = 256
    native_server: Path | None = None
    native_port: int | None = None
    gpu_layers: int = 0

    @classmethod
    def from_dict(cls, raw: dict[str, Any], *, base: Path) -> "PeerSpec":
        def path(name: str) -> Path:
            candidate = Path(os.path.expandvars(os.path.expanduser(str(raw[name]))))
            return (base / candidate).resolve() if not candidate.is_absolute() else candidate.resolve()

        return cls(
            peer_id=str(raw["id"]),
            role=str(raw["role"]),
            runtime=str(raw.get("runtime", "photon")),
            bundle=path("bundle"),
            source=path("source") if raw.get("source") else None,
            sidecar=path("sidecar") if raw.get("sidecar") else None,
            worker=path("worker"),
            cache=path("cache"),
            device=str(raw.get("device", "cpu")),
            context=int(raw.get("context", 4096)),
            threads=int(raw.get("threads", 4)),
            max_tokens=int(raw.get("max_tokens", 256)),
            native_server=path("native_server") if raw.get("native_server") else None,
            native_port=int(raw["native_port"]) if raw.get("native_port") else None,
            gpu_layers=int(raw.get("gpu_layers", 0)),
        )


class PeerProcess:
    def __init__(
        self,
        spec: PeerSpec,
        *,
        autonomous: bool = False,
        prefill_update_tag: bool = False,
    ) -> None:
        self.spec = spec
        self.autonomous = autonomous
        self.prefill_update_tag = prefill_update_tag
        self.process: subprocess.Popen[str] | None = None
        self.render = None
        self.log_file: Any = None

    def start(self) -> None:
        if self.process is not None:
            return
        if chat_template is None or render_request is None:
            raise RuntimeError("PHOTON runtime needs the repository photon-venv with gguf-py installed")
        config = resolve(self.spec.bundle, self.spec.cache)
        self.render = chat_template(Path(config["source"]["path"]))
        self.spec.cache.mkdir(parents=True, exist_ok=True)
        self.log_file = (self.spec.cache / "photon-worker.log").open("ab")
        try:
            self.process = subprocess.Popen(
                [
                    str(self.spec.worker),
                    "serve-internal",
                    str(self.spec.context),
                    str(self.spec.threads),
                    self.spec.device,
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=self.log_file,
                text=True,
                encoding="utf-8",
                bufsize=1,
            )
        except Exception:
            self.log_file.close()
            self.log_file = None
            raise
        self._send(config)
        ready = self._read()
        if not ready.get("ready"):
            raise RuntimeError(f"{self.spec.peer_id}: worker did not become ready: {ready}")

    def ask(self, messages: list[dict[str, str]]) -> str:
        if self.process is None:
            raise RuntimeError(f"{self.spec.peer_id}: worker is not running")
        request = render_request(self.render, messages)
        request.update(
            {
                "budget": self.spec.max_tokens,
                "stream": False,
                "temperature": 0,
                "top_p": 1,
                "seed": 42,
            }
        )
        if self.autonomous and self.prefill_update_tag:
            request["response_starts"] = ["UPDATE|"]
        self._send(request)
        result = self._read()
        if "error" in result:
            raise RuntimeError(f"{self.spec.peer_id}: {result['error']}")
        return str(result.get("text", ""))

    def stop(self) -> None:
        if self.process is None:
            return
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)
        self.process = None
        if self.log_file is not None:
            self.log_file.close()
            self.log_file = None

    def _send(self, value: dict[str, Any]) -> None:
        if self.process is None or self.process.stdin is None:
            raise RuntimeError(f"{self.spec.peer_id}: worker stdin is unavailable")
        self.process.stdin.write(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n")
        self.process.stdin.flush()

    def _read(self) -> dict[str, Any]:
        if self.process is None or self.process.stdout is None:
            raise RuntimeError(f"{self.spec.peer_id}: worker stdout is unavailable")
        line = self.process.stdout.readline()
        if not line:
            log = self.log_file.name if self.log_file is not None else "worker log unavailable"
            raise RuntimeError(f"{self.spec.peer_id}: worker exited; see {log}")
        value = json.loads(line)
        if not isinstance(value, dict):
            raise RuntimeError(f"{self.spec.peer_id}: worker returned a non-object")
        return value


class NativeServerProcess:
    """OpenAI-compatible localhost fallback for a peer without a .photon bundle."""

    def __init__(self, spec: PeerSpec) -> None:
        if spec.source is None or spec.native_server is None or spec.native_port is None:
            raise ValueError(f"{spec.peer_id}: native runtime needs source, native_server, and native_port")
        self.spec = spec
        self.base_url = f"http://127.0.0.1:{spec.native_port}"
        self.process: subprocess.Popen[bytes] | None = None
        self.log_file: Any = None

    def start(self) -> None:
        if self.process is not None:
            return
        self.spec.cache.mkdir(parents=True, exist_ok=True)
        self.log_file = (self.spec.cache / "native-server.log").open("ab")
        command = [
            str(self.spec.native_server),
            "-m",
            str(self.spec.source),
            "--host",
            "127.0.0.1",
            "--port",
            str(self.spec.native_port),
            "--alias",
            self.spec.peer_id,
            "--ctx-size",
            str(self.spec.context),
            "--threads",
            str(self.spec.threads),
            "--n-predict",
            str(self.spec.max_tokens),
            "--n-gpu-layers",
            str(self.spec.gpu_layers),
            "--jinja",
            "--reasoning",
            "off",
            "--reasoning-budget",
            "0",
            "-np",
            "1",
        ]
        if self.spec.gpu_layers > 0 and self.spec.device not in {"cpu", "none"}:
            command.extend(("--device", self.spec.device))
        self.process = subprocess.Popen(
            command,
            stdout=self.log_file,
            stderr=subprocess.STDOUT,
        )
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError(f"{self.spec.peer_id}: native server exited; see {self.log_file.name}")
            try:
                with urllib.request.urlopen(self.base_url + "/health", timeout=2) as response:
                    if response.status == 200:
                        return
            except (urllib.error.URLError, TimeoutError, OSError):
                time.sleep(0.5)
        raise RuntimeError(f"{self.spec.peer_id}: native server did not become ready; see {self.log_file.name}")

    def ask(self, messages: list[dict[str, str]]) -> str:
        if self.process is None:
            raise RuntimeError(f"{self.spec.peer_id}: native server is not running")
        body = json.dumps(
            {
                "model": self.spec.peer_id,
                "messages": messages,
                "max_tokens": self.spec.max_tokens,
                "temperature": 0,
                "top_p": 1,
                "seed": 42,
                "stop": ["\n"],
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
            with urllib.request.urlopen(request, timeout=600) as response:
                value = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")[-1000:]
            raise RuntimeError(f"{self.spec.peer_id}: native API error {error.code}: {detail}") from error
        if not isinstance(value, dict):
            raise RuntimeError(f"{self.spec.peer_id}: native API returned a non-object")
        try:
            return str(value["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError) as error:
            raise RuntimeError(f"{self.spec.peer_id}: native API response has no message content") from error

    def stop(self) -> None:
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=3)
            self.process = None
        if self.log_file is not None:
            self.log_file.close()
            self.log_file = None


class PhotonTriad:
    def __init__(self, config: dict[str, Any], *, config_path: Path) -> None:
        base = config_path.parent
        self.goal = str(config["goal"])
        self.topic = str(config.get("topic", "THP-TCPはどうあるべきか"))
        self.rounds = int(config.get("rounds", 1))
        self.speed_profile = str(config.get("speed_profile", "normal"))
        self.pseudo_emotion_required = bool(config.get("pseudo_emotion_required", False))
        self.peers = tuple(PeerSpec.from_dict(raw, base=base) for raw in config["peers"])
        if len(self.peers) != 3:
            raise ValueError("THP-TCP triad requires exactly three peers")
        if len({peer.peer_id for peer in self.peers}) != 3:
            raise ValueError("peer ids must be unique")
        raw_stages = config.get("stages", DEFAULT_STAGES)
        if not isinstance(raw_stages, list) or not raw_stages:
            raise ValueError("stages must be a non-empty list")
        self.stages = tuple(self._parse_stage(item) for item in raw_stages)
        self.transcript = self._path(config.get("transcript", "triad.thp"), base)
        self.tag_store_path = self._path(
            config.get("tag_store", str(self.transcript.with_suffix(".dict.json"))), base
        )
        self.ethics_dictionary_path = self._path(
            config.get("ethics_dictionary", str(self.transcript.with_suffix(".ethics.json"))), base
        )
        self.calibration_device = str(config.get("calibration_device", "cpu"))
        self.calibration_backend = str(config.get("calibration_backend", "auto"))
        self.autonomous_debate = bool(config.get("autonomous_debate", True))
        self.spontaneous_retries = max(0, int(config.get("spontaneous_retries", 2)))
        self.prefill_update_tag = bool(config.get("prefill_update_tag", False))

    @staticmethod
    def _path(value: str, base: Path) -> Path:
        path = Path(os.path.expandvars(os.path.expanduser(value)))
        return (base / path).resolve() if not path.is_absolute() else path.resolve()

    @staticmethod
    def _parse_stage(raw: Any) -> dict[str, str]:
        if not isinstance(raw, dict) or not str(raw.get("name", "")).strip() or not str(raw.get("instruction", "")).strip():
            raise ValueError("each stage requires name and instruction")
        name = str(raw["name"]).strip().upper()
        if not re.fullmatch(r"[A-Z0-9_-]+", name):
            raise ValueError(f"invalid stage name: {name}")
        return {"name": name, "instruction": str(raw["instruction"]).strip()}

    def status(self) -> list[dict[str, Any]]:
        result = []
        for peer in self.peers:
            is_photon = peer.runtime == "photon"
            result.append(
                {
                    "id": peer.peer_id,
                    "role": peer.role,
                    "runtime": peer.runtime,
                    "bundle": str(peer.bundle),
                    "bundle_present": peer.bundle.is_file(),
                    "source": str(peer.source) if peer.source is not None else None,
                    "source_present": peer.source is not None and peer.source.is_file(),
                    "conversion_required": is_photon and not peer.bundle.is_file() and peer.source is not None,
                    "worker": str(peer.worker),
                    "worker_present": (not is_photon)
                    or (peer.worker.is_file() and os.access(peer.worker, os.X_OK)),
                    "native_server": str(peer.native_server) if peer.native_server is not None else None,
                    "native_server_present": (not is_photon)
                    and peer.native_server is not None
                    and peer.native_server.is_file()
                    and os.access(peer.native_server, os.X_OK),
                    "native_port": peer.native_port,
                    "cache": str(peer.cache),
                    "device": peer.device,
                    "gpu_layers": peer.gpu_layers,
                }
            )
        return result

    def prepare(self) -> None:
        """Convert every missing source GGUF before any worker is started."""

        missing = []
        for item in self.status():
            if item["runtime"] == "photon":
                invalid = not item["worker_present"] or (
                    not item["bundle_present"] and not item["source_present"]
                )
            else:
                invalid = not item["native_server_present"] or not item["source_present"]
            if invalid:
                missing.append(item)
        if missing:
            raise RuntimeError(
                "cannot prepare triad; missing worker or source GGUF: "
                + json.dumps(missing, ensure_ascii=False)
            )
        for spec in self.peers:
            if spec.runtime != "photon":
                continue
            if spec.bundle.is_file():
                continue
            if spec.source is None:
                raise RuntimeError(f"{spec.peer_id}: no source GGUF configured")
            spec.bundle.parent.mkdir(parents=True, exist_ok=True)
            command = [
                sys.executable,
                str(ROOT / "shino-engine"),
                str(spec.source),
                "--worker",
                str(spec.worker),
                "--output",
                str(spec.bundle),
                "--calibration-device",
                self.calibration_device,
                "--calibration-backend",
                self.calibration_backend,
            ]
            if spec.sidecar is not None:
                command.extend(("--sidecar", str(spec.sidecar)))
            subprocess.run(command, check=True)
            if not spec.bundle.is_file():
                raise RuntimeError(f"{spec.peer_id}: conversion did not create {spec.bundle}")

    def run(self) -> dict[str, Any]:
        self.prepare()

        self.transcript.parent.mkdir(parents=True, exist_ok=True)
        peers = [
            PeerProcess(
                spec,
                autonomous=self.autonomous_debate,
                prefill_update_tag=self.prefill_update_tag,
            )
            if spec.runtime == "photon"
            else NativeServerProcess(spec)
            for spec in self.peers
        ]
        stats = {
            "rounds_requested": self.rounds,
            "turns": 0,
            "spontaneous_accepted": 0,
            "stalled_turns": 0,
            "pseudo_emotion_model": 0,
            "pseudo_emotion_fallback": 0,
            "wire_layout": "UPDATE:u=[tag_id8,polarity1B,self1,affect7B]",
            "tag_store": str(self.tag_store_path),
            "ethics_dictionary": str(self.ethics_dictionary_path),
            "ethics_counts": {"0": 0, "1": 0, "2": 0},
            "confirm_counts": {"0": 0, "1": 0, "2": 0},
            "tag_prefix_inferred": 0,
            "json_boundary_inferred": 0,
            "rejection_reasons": {},
            "stage_counts": {stage["name"]: 0 for stage in self.stages},
        }
        tag_store = TagStore(self.tag_store_path)
        ethics_dictionary = EthicalDictionary(self.ethics_dictionary_path)
        try:
            for peer in peers:
                peer.start()
            with self.transcript.open("wb") as stream:
                self._write_bootstrap(stream)
                shared: list[str] = []
                tag_ids: list[str] = []
                seen_answers: list[str] = []
                seen_issues: list[str] = []
                dictionary = PointerDictionary()
                stage_cursor = 0
                for round_index in range(1, self.rounds + 1):
                    for peer_index, (peer, spec) in enumerate(zip(peers, self.peers, strict=True)):
                        stage_spec = self.stages[stage_cursor % len(self.stages)]
                        stage_cursor += 1
                        stage = stage_spec["name"]
                        lookup = tag_store.lookup(tag_ids[-6:])
                        prompt = self._prompt(spec, round_index, shared, stage, stage_spec["instruction"], lookup)
                        answer = ""
                        affect = None
                        assessment: dict[str, Any] = {
                            "accepted": False,
                            "reasons": ["no response"],
                            "self_initiated": False,
                            "new_issue": "",
                            "challenge": "",
                            "proposal": "",
                            "next_action": "",
                            "technical_anchor": False,
                            "novel_answer": False,
                            "novel_issue": False,
                            "ethics_code": 2,
                            "confirm_code": 2,
                        }
                        for attempt in range(self.spontaneous_retries + 1):
                            request_prompt = prompt if attempt == 0 else self._repair_prompt(
                                answer, assessment["reasons"], seen_issues
                            )
                            answer = peer.ask(
                                [
                                    {"role": "system", "content": self._system_prompt(spec, stage, stage_spec["instruction"])},
                                    {"role": "user", "content": request_prompt},
                                ]
                            )
                            parsed_update = parse_update_tag(answer)
                            affect = parsed_update["affect"] if parsed_update is not None else None
                            assessment = assess_spontaneity(
                                answer,
                                seen_answers=seen_answers,
                                seen_issues=seen_issues,
                            )
                            if stage == "CONFIRM" and assessment["confirm_code"] == 2:
                                assessment["accepted"] = False
                                assessment["reasons"].append("confirmation is unknown")
                            if assessment["accepted"] and (
                                not self.pseudo_emotion_required or affect is not None
                            ):
                                break
                        affect_source = "model" if affect is not None else "harness-default"
                        if assessment.get("json_boundary_inferred"):
                            affect_source = "harness-default"
                            stats["json_boundary_inferred"] += 1
                        if self.pseudo_emotion_required and (affect is None or affect_source == "harness-default"):
                            affect = neutral_pseudo_emotion()
                        stats["turns"] += 1
                        if affect_source == "model":
                            stats["pseudo_emotion_model"] += 1
                        else:
                            stats["pseudo_emotion_fallback"] += 1
                        if assessment["accepted"]:
                            stats["spontaneous_accepted"] += 1
                            stats["stage_counts"][stage] += 1
                            seen_issues.append(assessment["new_issue"])
                        else:
                            stats["stalled_turns"] += 1
                            for reason in assessment["reasons"]:
                                stats["rejection_reasons"][reason] = stats["rejection_reasons"].get(reason, 0) + 1
                        stats["ethics_counts"][str(assessment["ethics_code"])] += 1
                        stats["confirm_counts"][str(assessment["confirm_code"])] += 1
                        if assessment.get("tag_inferred"):
                            stats["tag_prefix_inferred"] += 1
                        seen_answers.append(answer)
                        affect_vector = list((affect or neutral_pseudo_emotion()).values())
                        tag_bytes, tag_id = tag_store.register(
                            assessment, affect or neutral_pseudo_emotion(), stage
                        )
                        compact_payload: dict[str, Any] = {
                            "u": [
                                tag_bytes,
                                POLARITY_WIRE_CODES[assessment["polarity_code"]],
                                int(assessment["self_initiated"]),
                                bytes(affect_vector),
                            ],
                        }
                        message = ProtocolMessage(
                            message_id=f"{spec.peer_id}-r{round_index}",
                            session_id="photon-thp-tcp-triad",
                            turn_id=round_index,
                            sender=spec.peer_id,
                            recipient="triad",
                            kind=MessageKind.UPDATE,
                            mode=HarnessMode.REASONING,
                            goal_hash=goal_hash(self.goal),
                            payload=compact_payload,
                        )
                        frame = message.frame(admission=AdmissionState.LIVE_ACCEPTED)
                        stream.write(frame)
                        decoded = ProtocolMessage.from_frame(frame)
                        shared.append(self._compact_context(decoded, dictionary))
                        tag_ids.append(tag_id)
        finally:
            for peer in peers:
                peer.stop()
            tag_store.write()
            ethics_dictionary.write()
        committed = all(stats["stage_counts"][stage["name"]] > 0 for stage in self.stages)
        stats["debate_status"] = (
            "consensus-committed"
            if committed
            else "autonomous-progress"
            if stats["spontaneous_accepted"]
            else "transport-only"
        )
        stats["commit"] = committed
        return stats

    def _write_bootstrap(self, stream: Any) -> None:
        for spec in self.peers:
            hello = ProtocolMessage(
                message_id=f"bootstrap-{spec.peer_id}",
                session_id="photon-thp-tcp-triad",
                turn_id=0,
                sender="triad",
                recipient=spec.peer_id,
                kind=MessageKind.HELLO,
                mode=HarnessMode.REASONING,
                goal_hash=goal_hash(self.goal),
                payload={
                    "protocol": "THP-TCP",
                    "bootstrap": "json",
                    "binary_after": "LIVE_ACCEPTED",
                    "update_token": 0x13,
                    "update_schema": 1,
                    "update_layout": "u4=[tag_id8,polarity1B,self1,affect7B]",
                    "tag_dictionary": "external",
                    "polarity_codes": POLARITY_CODES,
                    "asm_reason": "1-6 instructions; no prose",
                    "ethics_axiom": ETHICS_AXIOM,
                    "ethics_criterion": ETHICS_CRITERION,
                    "ethics_codes": ETHICS_CODES,
                    "confirm_codes": CONFIRM_CODES,
                    "stage_sequence": [stage["name"] for stage in self.stages],
                    "stage_instructions": {stage["name"]: stage["instruction"] for stage in self.stages},
                    "topic": self.topic,
                    "pseudo_emotion_required": self.pseudo_emotion_required,
                    "autonomous_debate": self.autonomous_debate,
                    "speed_profile": self.speed_profile,
                    "role": spec.role,
                },
            )
            stream.write(hello.bootstrap_json() + b"\n")

    def _system_prompt(
        self, spec: PeerSpec, stage: str = "PROPOSE", stage_instruction: str = ""
    ) -> str:
        return (
            f"THP-TCP peer={spec.peer_id}; role={spec.role}; stage={stage}. "
            "Work autonomously on the supplied protocol problem. Current protocol facts: "
            "JSON bootstrap; HELLO, DICT_SNAPSHOT, DICT_ACK; READ/SYNC/LIVE admission; "
            "deterministic CBOR; max_datagram; CONT is transport fragmentation; UPDATE is semantic change; "
            "shared dictionary hashes must be verified before LIVE. The wire must minimize bytes, while "
            "tag meaning stays in an external dictionary and can be re-requested at a higher resolution. "
            "Pixel RGB triplets are only reversible grouping of three UTF-8 bytes, not semantic compression; "
            "do not delete dictionary/state meaning merely because bytes were packed. Compare compressed and "
            "uncompressed sizes and require exact round-trip; AVIF is a candidate only if the selected encoder "
            "proves exact pixels, while zstd or another byte codec may win for arbitrary/encrypted payloads. "
            f"Your role and stage instruction: {stage_instruction} "
            "Return exactly one small JSON object and no markdown: "
            "{\"issue\":\"redundant byte/token\",\"challenge\":\"replacement\","
            "\"evidence\":\"technical reason\",\"proposal\":\"adoptable consensus change\","
            "\"next_action\":\"executable test\"}. Keep every value concrete and <=48 UTF-8 bytes. "
            "Mention a real THP-TCP term such as CBOR, dictionary, pointer, UPDATE, CONT, READ, SYNC, LIVE, key, or delta. "
            "Do not emit placeholders, greetings, questions, explanations, copied prior text, or extra keys. "
            "The harness supplies fixed metadata (polarity, ethics, confirm, ASM, self, affect), moves meaning into "
            "the external dictionary, and emits the strict binary UPDATE wire record."
        )

    def _prompt(
        self,
        spec: PeerSpec,
        round_index: int,
        shared: list[str],
        stage: str = "PROPOSE",
        stage_instruction: str = "",
        lookup: str = "NONE",
    ) -> str:
        context = "\n".join(shared[-6:]) if shared else "NONE"
        return (
            f"STAGE={stage};SEED={self.topic};GOAL={self.goal};TURN={round_index};LEDGER_ID_ONLY=\n{context}\n"
            f"DICT_LOOKUP_EXTERNAL=\n{lookup}\nCHAIN_STEP={stage_instruction} "
            f"AXIOM={ETHICS_AXIOM};HARM_TEST={ETHICS_CRITERION};ETHICS=0(no_harm),1(harm_or_risk),2(unknown). "
            "Act now without an operator question. Invent exactly one concrete THP-TCP optimization. "
            "Name one real redundant byte/token in ISSUE, a real replacement in CHALLENGE, a technical "
            "reason in EVIDENCE, one CONSENSUS_PROPOSAL that all peers could adopt, an executable NEXT "
            "action, and a BLOCKER (use '-' if none). "
            "At least one JSON value must mention CBOR, dictionary, pointer, UPDATE, CONT, READ, SYNC, LIVE, key, delta, "
            "Pixel, AVIF, WebP, JPEG-XL, or zstd, and every compression claim must include an exact round-trip test. "
            "Emit only the five-key JSON object from the system instruction. Do not emit a template, zero-filled values, or prose."
        )

    @staticmethod
    def _repair_prompt(answer: str, reasons: list[str], seen_issues: list[str]) -> str:
        codes = "".join(REASON_CODES.get(reason, "X") for reason in reasons)
        issue_refs = ",".join(hashlib.sha256(item.encode("utf-8")).hexdigest()[:8] for item in seen_issues[-8:])
        return (
            f"REJECT={codes};USED={issue_refs};NOREPEAT=1;SELF=1;MIN=1;PTR=1. "
            "Emit one concrete protocol optimization only as exactly one JSON object with keys issue, challenge, "
            "evidence, proposal, next_action. Mention a THP-TCP term. No dialogue or prose. "
            "Never emit placeholder letters, zeroes, ellipses, markdown, or the previous output."
        )

    @staticmethod
    def _compact_context(message: ProtocolMessage, dictionary: PointerDictionary) -> str:
        payload = message.payload
        fields = payload.get("u", [])
        if len(fields) in (3, 4) and isinstance(fields[0], bytes):
            affect = ",".join(str(value) for value in fields[-1])
            if len(fields) == 4:
                return f"UPDATE|{fields[0].hex()}|{fields[1]}|{fields[2]}|{affect}"
            return f"UPDATE|{fields[0].hex()}|0|{fields[1]}|{affect}"
        additions = payload.get("d", [])
        if additions:
            dictionary.append(list(additions))
        fields = payload.get("u", [])
        if not isinstance(fields, list) or len(fields) != 7:
            return "UPDATE|0000000000000000|0|128,128,128,0,0,128,0"
        resolved = [dictionary.resolve(value) if value != "" else "0" for value in fields[:5]]
        affect = ",".join(str(value) for value in fields[6])
        return "UPDATE|" + "|".join([*resolved, str(fields[5]), affect])


def load_config(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError("triad config must be a JSON object")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--prepare", action="store_true", help="prepare PHOTON sources and validate native sources")
    parser.add_argument("--run", action="store_true", help="start the configured three-peer mixed runtime")
    parser.add_argument("--rounds", type=int, help="override the configured autonomous debate rounds")
    parser.add_argument("--transcript", type=Path, help="override the transcript output path")
    args = parser.parse_args(argv)
    config_path = args.config.resolve()
    triad = PhotonTriad(load_config(config_path), config_path=config_path)
    if args.rounds is not None:
        if args.rounds < 1:
            parser.error("--rounds must be positive")
        triad.rounds = args.rounds
    if args.transcript is not None:
        triad.transcript = triad._path(str(args.transcript), config_path.parent)
        triad.tag_store_path = triad.transcript.with_suffix(".dict.json")
        triad.ethics_dictionary_path = triad.transcript.with_suffix(".ethics.json")
    if args.prepare:
        triad.prepare()
        print(json.dumps({"mode": "prepare-complete", "peers": triad.status()}, ensure_ascii=False, indent=2))
        return 0
    if not args.run:
        print(json.dumps({
            "mode": "dry-run",
            "topic": triad.topic,
            "goal": triad.goal,
            "speed_profile": triad.speed_profile,
            "rounds": triad.rounds,
            "pseudo_emotion_required": triad.pseudo_emotion_required,
            "peers": triad.status(),
        }, ensure_ascii=False, indent=2))
        return 0
    stats = triad.run()
    print(json.dumps({"mode": "run-finished", "transcript": str(triad.transcript), **stats}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
