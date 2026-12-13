#!/usr/bin/env python3
"""Independent X25519/HKDF/AES-GCM verifier for encrypted THP-TCP fragments."""

from __future__ import annotations

import json
import sys
from hashlib import sha256
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey,
    X25519PublicKey,
)


def load_vector(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def raw_public_key(private_key: X25519PrivateKey) -> bytes:
    return private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )


def derive_material(vector: dict) -> tuple[bytes, bytes, bytes]:
    initiator = X25519PrivateKey.from_private_bytes(bytes.fromhex(vector["initiator_secret_hex"]))
    responder = X25519PrivateKey.from_private_bytes(bytes.fromhex(vector["responder_secret_hex"]))
    hello = bytes.fromhex(vector["hello_cbor_hex"])
    hello_ack = bytes.fromhex(vector["hello_ack_cbor_hex"])
    context_id = int(vector["context_id"])
    dict_hash = bytes.fromhex("ab" * 32)
    assert raw_public_key(initiator) in hello
    assert raw_public_key(responder) in hello_ack
    transcript = sha256(hello + hello_ack + context_id.to_bytes(4, "big") + dict_hash).digest()
    shared = initiator.exchange(X25519PublicKey.from_public_bytes(raw_public_key(responder)))

    def expand(info: bytes, length: int) -> bytes:
        return HKDF(
            algorithm=hashes.SHA256(), length=length, salt=transcript, info=info
        ).derive(shared)

    return (
        expand(b"THP-TCP key I->R", 32),
        expand(b"THP-TCP nonce I->R", 4),
        expand(b"THP-TCP key-id", 8),
    )


def verify(vector: dict) -> None:
    key, nonce_prefix, key_id = derive_material(vector)
    context_id = int(vector["context_id"])
    frames = [bytes.fromhex(frame) for frame in vector["frames"]]
    parts: dict[int, bytes] = {}
    message_id: bytes | None = None
    part_total: int | None = None
    original_token: int | None = None
    for sequence, frame in enumerate(frames):
        assert len(frame) == 64 or sequence == len(frames) - 1
        assert len(frame) >= 4
        token, flags = frame[:2]
        assert token == 0x13
        assert flags & 0x81 == 0x81
        payload_len = int.from_bytes(frame[2:4], "big")
        assert payload_len == len(frame) - 4
        fragment = frame[4:]
        assert len(fragment) > 19 + 28
        current_id = fragment[:16]
        part_no, current_total, current_token = fragment[16:19]
        if message_id is None:
            message_id, part_total, original_token = current_id, current_total, current_token
        assert current_id == message_id
        assert current_total == part_total
        assert current_token == original_token == 0x0B
        assert part_no not in parts

        envelope = fragment[19:]
        nonce, ciphertext, tag = envelope[:12], envelope[12:-16], envelope[-16:]
        assert nonce[:4] == nonce_prefix
        assert int.from_bytes(nonce[4:], "big") == sequence
        aad = (
            bytes((token, flags))
            + len(ciphertext).to_bytes(2, "big")
            + context_id.to_bytes(4, "big")
            + key_id
        )
        parts[part_no] = AESGCM(key).decrypt(nonce, ciphertext + tag, aad)
        if sequence == len(frames) - 1:
            assert flags & 0x40 == 0x40
        else:
            assert flags & 0x40 == 0

    assert part_total == len(frames) == len(parts)
    plaintext = b"".join(parts[index] for index in range(part_total))
    assert plaintext == bytes.fromhex(vector["plaintext_hex"])


def main() -> int:
    vector_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name(
        "encrypted_fragment_vectors.json"
    )
    verify(load_vector(vector_path))
    print("encrypted_fragment_vectors=PASS cases=1 fragments=14")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
