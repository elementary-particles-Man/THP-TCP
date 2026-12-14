# THP-TCP preflight boundary v1

Status: `PROPOSED / OUTER-NEGOTIATION / NO-PHASE0-CHANGE`

This is the generic startup boundary used before a peer is assumed to know
THP-TCP. It is not a THP-TCP Phase0 frame, is not a replacement for the
existing wire, and is not part of LIVE meaning exchange.

## Sequence

```text
J0  minified UTF-8 JSON capability probe
 -> C0  agreed crypto suite and mutual X25519 key exchange
 -> T0  existing THP-TCP HELLO / HELLO_ACK
 -> D0  existing DICT_SNAPSHOT / DICT_ACK
 -> L0  existing READ / SYNC / LIVE state machine
```

If J0 does not establish a common THP-TCP version, the sender stops at the
outer transport boundary and sends no THP-TCP token. A peer that does not know
THP-TCP can still parse J0 as ordinary JSON.

## J0 contract

J0 is a single minified UTF-8 JSON object. The producer uses the fixed key
order `f,v,peer,cap,next`; unknown keys are rejected during this proposal
phase. `f` is `COSM-PREFLIGHT`, `v` is `1`, and `next` is `CRYPTO` only when a
common THP-TCP and crypto capability exists.

The hash input is the exact UTF-8 byte sequence received: no BOM removal,
Unicode normalization, whitespace insertion, or JSON reserialization is
permitted before transcript hashing. A malformed object, duplicate key,
unsupported version, or capability contradiction terminates J0 with the outer
status `NO_COMMON_PROTOCOL`; no crypto or THP token follows.

The `cap` object advertises capabilities, not session secrets:

```json
{"f":"COSM-PREFLIGHT","v":1,"peer":"worker-a","cap":{"thp_tcp":[1],"crypto":[{"kx":"X25519","kdf":"HKDF-SHA256","aead":"AES-256-GCM"}],"cbor":[1],"dict":[2]},"next":"CRYPTO"}
```

No private key, session key, semantic dictionary body, model prompt, or
meaning explanation is placed in J0. The exact J0 bytes are retained as the
crypto transcript input by the outer Harness.

## C0 contract

After both J0 messages select the same crypto tuple, the existing approved
X25519, HKDF-SHA256, AES-256-GCM, nonce, replay, and authentication contract
is used. The implementation may use the existing `HELLO`/`HELLO_ACK` crypto
fields as the transition messages only after J0 has selected THP-TCP; no new
token or CBOR field is introduced here.

Failure at C0 terminates before dictionary exchange. A crypto success does not
mean that a semantic dictionary is accepted.

The stage gates are strict: C0 failure aborts the session; T0 failure aborts
before D0; D0 hash, generation, or definition failure enters the existing
SYNC/ERROR/repair boundary and does not permit LIVE. No silent downgrade or
model-generated substitute is allowed.

## T0 and dictionary boundary

Only after C0 succeeds does the existing Phase0 contract begin:

- `HELLO` / `HELLO_ACK` negotiate the existing protocol and datagram fields.
- `DICT_SNAPSHOT` carries the reassembled dictionary or `THP-DICT-PACK` bytes.
- `DICT_ACK` accepts the `semantic_dict_hash`; it never accepts a compression
  ratio or a PIG representation in place of the semantic identity.
- READ, SYNC, and LIVE remain gated by the existing dictionary acceptance and
  repair rules.

This ordering reduces negotiation waste without changing fixed tokens, frame
layout, AES-GCM, deterministic CBOR, CONT, UPDATE, or existing error paths.

## Status

The boundary is documented only. A generic J0/C0 orchestrator and an actual
unknown-peer integration test remain `NOT_IMPLEMENTED`; the current THP-TCP
Rust wire tests continue to cover T0 and later boundaries independently.
