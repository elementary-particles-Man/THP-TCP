#!/usr/bin/env python3
"""Dependency-free verifier for THP-TCP bootstrap Phase0 vectors."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def read_uint(data: bytes, pos: int) -> tuple[int, int]:
    if pos >= len(data):
        raise ValueError("truncated CBOR uint")
    initial = data[pos]
    pos += 1
    major, additional = initial >> 5, initial & 0x1F
    if major != 0:
        raise ValueError("map key/value is not an unsigned integer")
    if additional <= 23:
        return additional, pos
    widths = {24: 1, 25: 2, 26: 4, 27: 8}
    width = widths.get(additional)
    if width is None or pos + width > len(data):
        raise ValueError("invalid CBOR uint width")
    value = int.from_bytes(data[pos : pos + width], "big")
    minimum = {1: 24, 2: 256, 4: 65536, 8: 2**32}[width]
    if value < minimum:
        raise ValueError("non-canonical CBOR uint")
    return value, pos + width


def read_bytes(data: bytes, pos: int) -> tuple[bytes, int]:
    if pos >= len(data):
        raise ValueError("truncated CBOR bytes")
    initial = data[pos]
    pos += 1
    major, additional = initial >> 5, initial & 0x1F
    if major != 2:
        raise ValueError("field is not a byte string")
    if additional <= 23:
        length = additional
    else:
        widths = {24: 1, 25: 2, 26: 4, 27: 8}
        width = widths.get(additional)
        if width is None or pos + width > len(data):
            raise ValueError("invalid CBOR bytes length")
        length = int.from_bytes(data[pos : pos + width], "big")
        minimum = {1: 24, 2: 256, 4: 65536, 8: 2**32}[width]
        if length < minimum:
            raise ValueError("non-canonical CBOR bytes length")
        pos += width
    end = pos + length
    if end > len(data):
        raise ValueError("truncated CBOR byte string")
    return data[pos:end], end


def read_map(data: bytes, byte_keys: set[int]) -> list[int]:
    if not data or data[0] >> 5 != 5:
        raise ValueError("payload is not a CBOR map")
    additional = data[0] & 0x1F
    if additional > 23:
        raise ValueError("indefinite or extended map lengths are not allowed in fixture")
    pos = 1
    keys: list[int] = []
    for _ in range(additional):
        key, pos = read_uint(data, pos)
        if keys and key <= keys[-1]:
            raise ValueError("CBOR map keys are not in canonical order")
        keys.append(key)
        if key in byte_keys:
            _, pos = read_bytes(data, pos)
        else:
            _, pos = read_uint(data, pos)
    if pos != len(data):
        raise ValueError("trailing CBOR data")
    return keys


def verify(path: Path) -> None:
    document = json.loads(path.read_text(encoding="utf-8"))
    assert document["schema"] == "THP-TCP-Bootstrap-Vectors"
    for vector in document["vectors"]:
        frame = bytes.fromhex(vector["frame_hex"])
        assert len(frame) >= 4, vector["case_id"]
        assert frame[0] == vector["token"], vector["case_id"]
        assert frame[1] == vector["flags"], vector["case_id"]
        payload_length = int.from_bytes(frame[2:4], "big")
        assert payload_length == len(frame) - 4, vector["case_id"]
        byte_keys = {
            1: {3, 7, 64},
            2: {7},
            3: {3},
            4: {1},
        }[vector["token"]]
        keys = read_map(frame[4:], byte_keys)
        assert keys == vector["required_keys"], vector["case_id"]
    print(f"bootstrap_vectors=PASS cases={len(document['vectors'])}")


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("bootstrap_vectors.json"))
