"""PROTON semantic profile carried by THP-TCP and KAIRO-BURST.

PROTON owns the model-neutral control envelope. THP-TCP owns semantic
admission and binary datagram framing; COSM-KAIRO owns the Header/Data/Footer
burst transaction and commit boundary. This module deliberately does not
reimplement either transport.
"""

from __future__ import annotations

import hashlib
import json
import struct
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping

from .types import HarnessMode


PROTOCOL_VERSION = 1
MAX_FRAME_BYTES = 65_539  # THP-TCP Phase0 header (4B) + u16be payload.
FORBIDDEN_PAYLOAD_KEYS = frozenset({"chain_of_thought", "hidden_reasoning"})

# THP-TCP v1.0.1/v1.0.2 fixed token table.
THP_TOKEN_HELLO = 0x01
THP_TOKEN_ERROR = 0x06
THP_TOKEN_READ_THIS = 0x08
THP_TOKEN_SYNC_REQUEST = 0x09
THP_TOKEN_SYNC_DELTA = 0x0A
THP_TOKEN_LIVE_STATE_DELTA = 0x0B
THP_TOKEN_UPDATE = 0x13

# THP-TCP Phase0 flags. Reserved bits are not emitted by this adapter.
F_CONT = 0x80
F_LAST = 0x40
F_ENC = 0x01
THP_DEFINED_FLAGS = F_CONT | F_LAST | F_ENC
THP_FRAGMENT_HEADER_BYTES = 19  # MSG_ID(16) + PART_NO + PART_TOTAL + ORIG_TOKEN
UPDATE_SCHEMA = 1
UPDATE_FIELD_COUNT = 7
UPDATE_WIRE_FIELD_COUNT = 4


class MessageKind(str, Enum):
    HELLO = "hello"
    TASK = "task"
    PLAN = "plan"
    EVIDENCE = "evidence"
    ACTION = "action"
    TOOL_REQUEST = "tool_request"
    TOOL_RESULT = "tool_result"
    HANDOFF = "handoff"
    ESCALATE = "escalate"
    DONE = "done"
    ERROR = "error"
    UPDATE = "update"


class ClaimStatus(str, Enum):
    CONFIRMED = "confirmed"
    DERIVED = "derived"
    UNVERIFIED = "unverified"


class AdmissionState(str, Enum):
    """THP-TCP v1.0.3 peer-admission states."""

    UNKNOWN = "unknown"
    READ_REQUIRED = "read_required"
    SYNC_REQUIRED = "sync_required"
    LIVE_ACCEPTED = "live_accepted"


class ProtocolError(ValueError):
    pass


@dataclass(frozen=True)
class ThpFrame:
    token: int
    flags: int
    payload: bytes


@dataclass(frozen=True)
class Evidence:
    digest: str
    status: ClaimStatus
    source: str

    def as_dict(self) -> dict[str, str]:
        return {"digest": self.digest, "status": self.status.value, "source": self.source}


@dataclass(frozen=True)
class Progress:
    action: str
    status: str
    next_action: str
    changed_artifacts: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "status": self.status,
            "next_action": self.next_action,
            "changed_artifacts": list(self.changed_artifacts),
        }


@dataclass(frozen=True)
class ProtocolMessage:
    """PROTON's semantic envelope; not a transport transaction."""

    message_id: str
    session_id: str
    turn_id: int
    sender: str
    recipient: str
    kind: MessageKind
    mode: HarnessMode
    goal_hash: str
    payload: Mapping[str, Any] = field(default_factory=dict)
    evidence: tuple[Evidence, ...] = ()
    progress: Progress | None = None
    requires_approval: bool = False
    capabilities: tuple[str, ...] = ()
    version: int = PROTOCOL_VERSION

    def as_dict(self) -> dict[str, Any]:
        _validate_message(self)
        return {
            "version": self.version,
            "message_id": self.message_id,
            "session_id": self.session_id,
            "turn_id": self.turn_id,
            "sender": self.sender,
            "recipient": self.recipient,
            "kind": self.kind.value,
            "mode": self.mode.value,
            "goal_hash": self.goal_hash,
            "payload": dict(self.payload),
            "evidence": [item.as_dict() for item in self.evidence],
            "progress": self.progress.as_dict() if self.progress else None,
            "requires_approval": self.requires_approval,
            "capabilities": list(self.capabilities),
        }

    def encode(self) -> bytes:
        """Canonical JSON for the mandatory first/bootstrap exchange."""

        return json.dumps(
            self.as_dict(), ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")

    def bootstrap_json(self) -> bytes:
        """Return the human/bootstrap form used for the first exchange."""

        return self.encode()

    def encode_cbor(self) -> bytes:
        """Deterministic CBOR representation after protocol admission."""

        return _cbor_encode(self.as_dict())

    def frame(self, *, admission: AdmissionState | None = None, flags: int = 0) -> bytes:
        """Encode a THP-TCP Phase0 frame after JSON bootstrap/admission."""

        if self.kind is MessageKind.HELLO:
            raise ProtocolError("first HELLO exchange is JSON bootstrap, not a binary frame")
        token = _token_for_message(self, admission)
        payload = _thp_payload_for_message(self, token)
        return encode_thp_frame(token, payload, flags=flags)

    @classmethod
    def decode(cls, body: bytes) -> "ProtocolMessage":
        try:
            raw = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProtocolError("invalid UTF-8 or JSON message") from exc
        return cls._from_raw(raw)

    @classmethod
    def decode_cbor(cls, body: bytes) -> "ProtocolMessage":
        return cls._from_raw(_cbor_decode(body))

    @classmethod
    def from_frame(cls, frame: bytes) -> "ProtocolMessage":
        parsed = decode_thp_frame(frame)
        if parsed.flags & F_CONT:
            raise ProtocolError("fragmented frame must be reassembled before envelope decoding")
        if parsed.token not in (THP_TOKEN_ERROR, THP_TOKEN_LIVE_STATE_DELTA, THP_TOKEN_UPDATE):
            raise ProtocolError(f"frame token does not carry a PROTON envelope: {parsed.token}")
        if parsed.token == THP_TOKEN_LIVE_STATE_DELTA:
            raw = _cbor_decode(parsed.payload)
            if not isinstance(raw, Mapping) or 11 not in raw:
                raise ProtocolError("LIVE_STATE_DELTA lacks PROTON domain payload")
            message = cls.decode_cbor(bytes(raw[11]))
        elif parsed.token == THP_TOKEN_UPDATE:
            message = _decode_compact_update(parsed.payload)
        else:
            message = cls.decode_cbor(parsed.payload)
        if parsed.token == THP_TOKEN_ERROR and message.kind is not MessageKind.ERROR:
            raise ProtocolError("ERROR token carries a non-ERROR PROTON message")
        if parsed.token == THP_TOKEN_UPDATE and message.kind is not MessageKind.UPDATE:
            raise ProtocolError("UPDATE token carries a non-UPDATE PROTON message")
        return message

    @classmethod
    def _from_raw(cls, raw: Any) -> "ProtocolMessage":
        if not isinstance(raw, Mapping):
            raise ProtocolError("message must be a map")
        try:
            evidence = tuple(
                Evidence(str(e["digest"]), ClaimStatus(e["status"]), str(e["source"]))
                for e in raw.get("evidence", [])
            )
            p = raw.get("progress")
            progress = (
                Progress(
                    str(p["action"]),
                    str(p["status"]),
                    str(p["next_action"]),
                    tuple(str(x) for x in p.get("changed_artifacts", [])),
                )
                if p is not None
                else None
            )
            message = cls(
                message_id=str(raw["message_id"]),
                session_id=str(raw["session_id"]),
                turn_id=int(raw["turn_id"]),
                sender=str(raw["sender"]),
                recipient=str(raw["recipient"]),
                kind=MessageKind(raw["kind"]),
                mode=HarnessMode(raw["mode"]),
                goal_hash=str(raw["goal_hash"]),
                payload=dict(raw.get("payload", {})),
                evidence=evidence,
                progress=progress,
                requires_approval=bool(raw.get("requires_approval", False)),
                capabilities=tuple(str(x) for x in raw.get("capabilities", [])),
                version=int(raw.get("version", 0)),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ProtocolError("message schema validation failed") from exc
        _validate_message(message)
        return message


def goal_hash(goal: str) -> str:
    return hashlib.sha256(goal.encode("utf-8")).hexdigest()


def encode_thp_frame(token: int, payload: bytes, *, flags: int = 0) -> bytes:
    """Encode `[TOKEN:u8][FLAGS:u8][LEN:u16be][PAYLOAD]`."""

    if not 0 <= token <= 0xFF:
        raise ProtocolError("THP token must fit in u8")
    if flags & ~THP_DEFINED_FLAGS:
        raise ProtocolError("sender attempted to emit a reserved THP flag")
    if flags & F_LAST and not flags & F_CONT:
        raise ProtocolError("F_LAST requires F_CONT")
    if len(payload) > 0xFFFF:
        raise ProtocolError("THP payload exceeds u16be length")
    return bytes((token, flags)) + struct.pack(">H", len(payload)) + payload


def decode_thp_frame(frame: bytes) -> ThpFrame:
    if len(frame) < 4:
        raise ProtocolError("truncated THP-TCP Phase0 header")
    token, flags = frame[0], frame[1]
    (length,) = struct.unpack(">H", frame[2:4])
    if len(frame) != 4 + length:
        raise ProtocolError("invalid THP-TCP Phase0 length")
    if flags & F_LAST and not flags & F_CONT:
        raise ProtocolError("F_LAST requires F_CONT")
    payload = frame[4:]
    if flags & F_CONT:
        _validate_fragment_header(payload)
    return ThpFrame(token, flags, payload)


def fragment_thp_payload(
    token: int,
    payload: bytes,
    *,
    max_datagram: int,
    message_id: bytes,
    flags: int = 0,
) -> tuple[bytes, ...]:
    """Fragment a logical THP payload; KAIRO-BURST remains the carrier."""

    if len(message_id) != 16:
        raise ProtocolError("fragment message_id must be exactly 16 bytes")
    if max_datagram < 4 + THP_FRAGMENT_HEADER_BYTES + 1:
        raise ProtocolError("max_datagram leaves no room for a fragment payload")
    if flags & ~F_ENC:
        raise ProtocolError("fragment flags may only carry F_ENC as a base flag")
    max_payload = max_datagram - 4
    if len(payload) <= max_payload:
        return (encode_thp_frame(token, payload, flags=flags),)
    part_capacity = max_payload - THP_FRAGMENT_HEADER_BYTES
    parts = (len(payload) + part_capacity - 1) // part_capacity
    if parts > 0xFF:
        raise ProtocolError("logical payload requires more than 255 fragments")
    frames = []
    for part_no in range(parts):
        start = part_no * part_capacity
        chunk = payload[start : start + part_capacity]
        fragment_payload = message_id + bytes((part_no, parts, token)) + chunk
        fragment_flags = flags | F_CONT
        if part_no == parts - 1:
            fragment_flags |= F_LAST
        frames.append(encode_thp_frame(token, fragment_payload, flags=fragment_flags))
    return tuple(frames)


def reassemble_thp_fragments(frames: tuple[bytes, ...] | list[bytes]) -> tuple[int, bytes]:
    if not frames:
        raise ProtocolError("no fragments to reassemble")
    parsed = [decode_thp_frame(frame) for frame in frames]
    if any(not item.flags & F_CONT for item in parsed):
        raise ProtocolError("all frames must be fragmented")
    message_id, _, part_total, original_token, _ = _fragment_parts(parsed[0].payload)
    if len(parsed) != part_total:
        raise ProtocolError("fragment set is incomplete")
    chunks: dict[int, bytes] = {}
    for item in parsed:
        current_id, part_no, current_total, current_token, chunk = _fragment_parts(item.payload)
        if current_id != message_id or current_total != part_total or current_token != original_token:
            raise ProtocolError("fragment set metadata mismatch")
        if part_no in chunks:
            raise ProtocolError("duplicate fragment part")
        if bool(item.flags & F_LAST) != (part_no == part_total - 1):
            raise ProtocolError("invalid F_LAST placement")
        chunks[part_no] = chunk
    if set(chunks) != set(range(part_total)):
        raise ProtocolError("fragment set is incomplete")
    return original_token, b"".join(chunks[index] for index in range(part_total))


def _token_for_message(message: ProtocolMessage, admission: AdmissionState | None) -> int:
    if message.kind is MessageKind.ERROR:
        return THP_TOKEN_ERROR
    if admission is not AdmissionState.LIVE_ACCEPTED:
        raise ProtocolError("normal PROTON traffic requires THP-TCP LIVE_ACCEPTED admission")
    if message.kind is MessageKind.UPDATE:
        return THP_TOKEN_UPDATE
    return THP_TOKEN_LIVE_STATE_DELTA


def _thp_payload_for_message(message: ProtocolMessage, token: int) -> bytes:
    if token == THP_TOKEN_UPDATE:
        return _encode_compact_update(message)
    if token == THP_TOKEN_ERROR:
        return message.encode_cbor()
    # THP-TCP LIVE_STATE_DELTA: state_id, delta_seq, intent, domain_payload.
    # The complete PROTON envelope is domain-local bytes; it does not redefine
    # the fixed THP token table.
    live_payload: dict[int, Any] = {
        0: bytes.fromhex(message.goal_hash),
        1: message.turn_id,
        2: _message_kind_code(message.kind),
        11: message.encode_cbor(),
    }
    return _cbor_encode(live_payload)


def _message_kind_code(kind: MessageKind) -> int:
    return {
        MessageKind.TASK: 1,
        MessageKind.PLAN: 2,
        MessageKind.EVIDENCE: 3,
        MessageKind.ACTION: 4,
        MessageKind.TOOL_REQUEST: 5,
        MessageKind.TOOL_RESULT: 6,
        MessageKind.HANDOFF: 7,
        MessageKind.ESCALATE: 8,
        MessageKind.DONE: 9,
        MessageKind.HELLO: 10,
        MessageKind.ERROR: 11,
        MessageKind.UPDATE: 19,
    }[kind]


def _encode_compact_update(message: ProtocolMessage) -> bytes:
    """Encode UPDATE without repeating human-readable envelope labels.

    Numeric keys are the wire contract. The semantic body is positional:
    ``u=[issue, challenge, evidence, next, blocker, self_init, affect]``.
    ``d`` is an optional session dictionary append; integer values in the
    first five positions are dictionary pointers. UPDATE is content-level
    state; transport fragmentation remains F_CONT/CONT's job.
    """

    _validate_message(message)
    if message.kind is not MessageKind.UPDATE:
        raise ProtocolError("compact UPDATE requires MessageKind.UPDATE")
    body = message.payload
    fields = body.get("u")
    if not isinstance(fields, (list, tuple)) or len(fields) not in (UPDATE_FIELD_COUNT, 3, UPDATE_WIRE_FIELD_COUNT):
        raise ProtocolError("UPDATE payload requires a seven-item semantic or fixed ID u array")
    self_index = 5 if len(fields) == UPDATE_FIELD_COUNT else (1 if len(fields) == 3 else 2)
    affect_index = 6 if len(fields) == UPDATE_FIELD_COUNT else (2 if len(fields) == 3 else 3)
    if len(fields) == UPDATE_WIRE_FIELD_COUNT and (
        not isinstance(fields[0], bytes) or len(fields[0]) != 8
    ):
        raise ProtocolError("ID UPDATE tag_id must be exactly eight bytes")
    if len(fields) == UPDATE_WIRE_FIELD_COUNT and (not isinstance(fields[1], int) or not 0 <= fields[1] <= 3):
        raise ProtocolError("UPDATE polarity code must be 0..3")
    if len(fields) == 3 and (not isinstance(fields[0], bytes) or len(fields[0]) != 8):
        raise ProtocolError("legacy ID UPDATE tag_id must be exactly eight bytes")
    if not isinstance(fields[self_index], int) or fields[self_index] not in (0, 1):
        raise ProtocolError("UPDATE self-init flag must be 0 or 1")
    affect = fields[affect_index]
    if len(fields) == UPDATE_WIRE_FIELD_COUNT:
        if not isinstance(affect, bytes) or len(affect) != 7:
            raise ProtocolError("wire UPDATE affect vector must be exactly seven bytes")
    elif not isinstance(affect, (list, tuple)) or len(affect) != 7:
        raise ProtocolError("UPDATE affect vector must contain seven integers")
    if not isinstance(affect, bytes) and any(not isinstance(value, int) or not 0 <= value <= 255 for value in affect):
        raise ProtocolError("UPDATE affect values must be u8")

    update_body: dict[int, Any] = {0: list(fields)}
    digest = body.get("h")
    if digest is not None:
        if not isinstance(digest, str) or len(digest) != 64:
            raise ProtocolError("UPDATE h must be a SHA-256 hex digest")
        try:
            update_body[1] = bytes.fromhex(digest)
        except ValueError as exc:
            raise ProtocolError("UPDATE h must be a SHA-256 hex digest") from exc
    dictionary = body.get("d", ())
    if dictionary:
        if not isinstance(dictionary, (list, tuple)) or any(
            not isinstance(item, str) or not item for item in dictionary
        ):
            raise ProtocolError("UPDATE d must be a non-empty string append list")
        update_body[2] = list(dictionary)

    mode_code = {
        HarnessMode.RULED: 0,
        HarnessMode.CONVERSATION: 1,
        HarnessMode.REASONING: 2,
    }[message.mode]
    envelope: dict[int, Any] = {
        0: UPDATE_SCHEMA,
        1: message.version,
        2: message.message_id,
        3: message.session_id,
        4: message.turn_id,
        5: message.sender,
        6: message.recipient,
        7: bytes.fromhex(message.goal_hash),
        8: mode_code,
        9: update_body,
    }
    if message.requires_approval:
        envelope[10] = True
    if message.capabilities:
        envelope[11] = list(message.capabilities)
    if message.evidence:
        envelope[12] = [item.as_dict() for item in message.evidence]
    if message.progress is not None:
        envelope[13] = message.progress.as_dict()
    return _cbor_encode(envelope)


def _decode_compact_update(body: bytes) -> ProtocolMessage:
    raw = _cbor_decode(body)
    if not isinstance(raw, Mapping) or raw.get(0) != UPDATE_SCHEMA:
        raise ProtocolError("invalid compact UPDATE schema")
    update_body = raw.get(9)
    if not isinstance(update_body, Mapping) or 0 not in update_body:
        raise ProtocolError("compact UPDATE body is missing u")
    fields = update_body[0]
    if not isinstance(fields, list) or len(fields) not in (UPDATE_FIELD_COUNT, 3, UPDATE_WIRE_FIELD_COUNT):
        raise ProtocolError("compact UPDATE u must contain seven semantic or fixed ID items")
    self_index = 5 if len(fields) == UPDATE_FIELD_COUNT else (1 if len(fields) == 3 else 2)
    affect_index = 6 if len(fields) == UPDATE_FIELD_COUNT else (2 if len(fields) == 3 else 3)
    if len(fields) == UPDATE_WIRE_FIELD_COUNT and (
        not isinstance(fields[0], bytes) or len(fields[0]) != 8
    ):
        raise ProtocolError("compact ID UPDATE tag_id must be exactly eight bytes")
    if len(fields) == UPDATE_WIRE_FIELD_COUNT and (not isinstance(fields[1], int) or not 0 <= fields[1] <= 3):
        raise ProtocolError("compact UPDATE polarity code must be 0..3")
    if len(fields) == 3 and (not isinstance(fields[0], bytes) or len(fields[0]) != 8):
        raise ProtocolError("compact legacy UPDATE tag_id must be exactly eight bytes")
    if not isinstance(fields[self_index], int) or fields[self_index] not in (0, 1):
        raise ProtocolError("compact UPDATE self-init flag must be 0 or 1")
    affect = fields[affect_index]
    if len(fields) == UPDATE_WIRE_FIELD_COUNT:
        if not isinstance(affect, bytes) or len(affect) != 7:
            raise ProtocolError("compact wire UPDATE affect vector must be exactly seven bytes")
    elif not isinstance(affect, list) or len(affect) != 7 or any(
        not isinstance(value, int) or not 0 <= value <= 255 for value in affect
    ):
        raise ProtocolError("compact UPDATE affect vector must contain seven u8 values")
    try:
        goal = raw[7]
        if not isinstance(goal, bytes) or len(goal) != 32:
            raise ProtocolError("compact UPDATE goal hash must be 32 bytes")
        mode = {
            0: HarnessMode.RULED,
            1: HarnessMode.CONVERSATION,
            2: HarnessMode.REASONING,
        }[raw[8]]
        payload: dict[str, Any] = {"u": fields}
        if 1 in update_body:
            digest = update_body[1]
            if not isinstance(digest, bytes) or len(digest) != 32:
                raise ProtocolError("compact UPDATE h must be 32 bytes")
            payload["h"] = digest.hex()
        if 2 in update_body:
            dictionary = update_body[2]
            if not isinstance(dictionary, list) or any(not isinstance(item, str) for item in dictionary):
                raise ProtocolError("compact UPDATE d must be a string list")
            payload["d"] = dictionary
        raw_message = {
            "version": int(raw[1]),
            "message_id": str(raw[2]),
            "session_id": str(raw[3]),
            "turn_id": int(raw[4]),
            "sender": str(raw[5]),
            "recipient": str(raw[6]),
            "kind": MessageKind.UPDATE.value,
            "mode": mode.value,
            "goal_hash": goal.hex(),
            "payload": payload,
            "evidence": raw.get(12, []),
            "progress": raw.get(13),
            "requires_approval": bool(raw.get(10, False)),
            "capabilities": raw.get(11, []),
        }
    except (KeyError, TypeError, ValueError) as exc:
        raise ProtocolError("compact UPDATE envelope is malformed") from exc
    return ProtocolMessage._from_raw(raw_message)


def _validate_message(message: ProtocolMessage) -> None:
    if message.version != PROTOCOL_VERSION:
        raise ProtocolError(f"unsupported protocol version: {message.version}")
    for name, value in (
        ("message_id", message.message_id),
        ("session_id", message.session_id),
        ("sender", message.sender),
        ("recipient", message.recipient),
    ):
        if not value:
            raise ProtocolError(f"{name} is empty")
    if message.turn_id < 0:
        raise ProtocolError("turn_id must be non-negative")
    if len(message.goal_hash) != 64 or any(c not in "0123456789abcdef" for c in message.goal_hash):
        raise ProtocolError("goal_hash must be a lowercase SHA-256 hex digest")
    if not isinstance(message.payload, Mapping):
        raise ProtocolError("payload must be an object")
    if FORBIDDEN_PAYLOAD_KEYS.intersection(message.payload):
        raise ProtocolError("hidden chain-of-thought cannot cross PROTON-ILP")
    for item in message.evidence:
        if len(item.digest) != 64 or any(c not in "0123456789abcdef" for c in item.digest):
            raise ProtocolError("evidence digest must be a lowercase SHA-256 hex digest")


def _validate_fragment_header(payload: bytes) -> None:
    if len(payload) < THP_FRAGMENT_HEADER_BYTES:
        raise ProtocolError("fragment payload is missing its 19-byte header")
    _, part_no, part_total, _, _ = _fragment_parts(payload)
    if part_total == 0 or part_no >= part_total:
        raise ProtocolError("invalid THP fragment part numbering")


def _fragment_parts(payload: bytes) -> tuple[bytes, int, int, int, bytes]:
    if len(payload) < THP_FRAGMENT_HEADER_BYTES:
        raise ProtocolError("fragment payload is too short")
    return payload[:16], payload[16], payload[17], payload[18], payload[19:]


# Minimal deterministic CBOR codec for the THP-TCP types used by this adapter.
# It intentionally omits floats, tags, indefinite lengths, and other types
# outside the PROTON control plane.
def _cbor_encode(value: Any) -> bytes:
    if value is None:
        return b"\xf6"
    if value is False:
        return b"\xf4"
    if value is True:
        return b"\xf5"
    if isinstance(value, int) and not isinstance(value, bool):
        return _cbor_head(0, value) if value >= 0 else _cbor_head(1, -1 - value)
    if isinstance(value, bytes):
        return _cbor_head(2, len(value)) + value
    if isinstance(value, str):
        encoded = value.encode("utf-8")
        return _cbor_head(3, len(encoded)) + encoded
    if isinstance(value, (tuple, list)):
        return _cbor_head(4, len(value)) + b"".join(_cbor_encode(item) for item in value)
    if isinstance(value, Mapping):
        entries = [(_cbor_encode(key), _cbor_encode(item)) for key, item in value.items()]
        entries.sort(key=lambda item: (len(item[0]), item[0]))
        return _cbor_head(5, len(entries)) + b"".join(key + item for key, item in entries)
    raise ProtocolError(f"unsupported deterministic CBOR type: {type(value).__name__}")


def _cbor_head(major: int, value: int) -> bytes:
    if value < 0:
        raise ProtocolError("CBOR length/value cannot be negative")
    prefix = major << 5
    if value < 24:
        return bytes((prefix | value,))
    if value <= 0xFF:
        return bytes((prefix | 24, value))
    if value <= 0xFFFF:
        return bytes((prefix | 25,)) + struct.pack(">H", value)
    if value <= 0xFFFFFFFF:
        return bytes((prefix | 26,)) + struct.pack(">I", value)
    if value <= 0xFFFFFFFFFFFFFFFF:
        return bytes((prefix | 27,)) + struct.pack(">Q", value)
    raise ProtocolError("CBOR integer/length exceeds u64")


def _cbor_decode(body: bytes) -> Any:
    value, offset = _cbor_decode_one(body, 0)
    if offset != len(body):
        raise ProtocolError("trailing bytes after CBOR value")
    return value


def _cbor_decode_one(body: bytes, offset: int) -> tuple[Any, int]:
    if offset >= len(body):
        raise ProtocolError("truncated CBOR value")
    initial = body[offset]
    offset += 1
    major, additional = initial >> 5, initial & 0x1F
    if additional == 31:
        raise ProtocolError("indefinite-length CBOR is not permitted")
    if major in (0, 1, 2, 3, 4, 5):
        value, offset = _cbor_uint(body, offset, additional)
    if major == 0:
        return value, offset
    if major == 1:
        return -1 - value, offset
    if major == 2:
        end = offset + value
        if end > len(body):
            raise ProtocolError("truncated CBOR bytes")
        return body[offset:end], end
    if major == 3:
        end = offset + value
        if end > len(body):
            raise ProtocolError("truncated CBOR text")
        try:
            return body[offset:end].decode("utf-8"), end
        except UnicodeDecodeError as exc:
            raise ProtocolError("invalid UTF-8 in CBOR text") from exc
    if major == 4:
        items = []
        for _ in range(value):
            item, offset = _cbor_decode_one(body, offset)
            items.append(item)
        return items, offset
    if major == 5:
        mapping: dict[Any, Any] = {}
        for _ in range(value):
            key, offset = _cbor_decode_one(body, offset)
            item, offset = _cbor_decode_one(body, offset)
            try:
                if key in mapping:
                    raise ProtocolError("duplicate CBOR map key")
                mapping[key] = item
            except TypeError as exc:
                raise ProtocolError("unhashable CBOR map key") from exc
        return mapping, offset
    if major == 7 and additional in (20, 21, 22):
        return {20: False, 21: True, 22: None}[additional], offset
    raise ProtocolError("unsupported CBOR major type")


def _cbor_uint(body: bytes, offset: int, additional: int) -> tuple[int, int]:
    widths = {24: 1, 25: 2, 26: 4, 27: 8}
    if additional < 24:
        return additional, offset
    width = widths.get(additional)
    if width is None or offset + width > len(body):
        raise ProtocolError("invalid or truncated CBOR integer/length")
    raw = int.from_bytes(body[offset : offset + width], "big")
    minimum = 24 if width == 1 else 1 << (8 * (width - 1))
    if raw < minimum:
        raise ProtocolError("non-shortest CBOR integer/length")
    return raw, offset + width
