# TASK-B checkpoint — PHOTON HTTP triad and encrypted fragments

- WORK_ID: `THP-TCP-ADMIN-CONTINUE-20261213`
- Baseline: `25fc18978f96bf915d1dc36ae6f2c15af8076d56`
- PHOTON worker: `v1.4-alpha-2-ga1d4628`, binary SHA-256 `3ce3339ce27a95395c9c7f6274ae3f0767375752265a5275cd021dbc65e3a27b`
- Scope: TASK-A runtime observation and TASK-B protocol evidence. The THP-TCP wire implementation remains separate from PHOTON runtime optimization.

## Verified

- Rust workspace: 18 tests passed; `cargo fmt --all -- --check` passed; `cargo clippy --workspace --all-targets -- -D warnings` passed.
- Encrypted Phase-0 fragments: Rust round-trip and tamper/no-receiver-state-advance tests passed.
- Independent Python decoder: `tests/interop/verify_encrypted_fragment_vectors.py` passed, 1 vector / 14 fragments.
- Existing bootstrap vectors: 4/4 passed.
- Existing interop score: 6/6 passed.
- PHOTON HTTP endpoints: Temper `18082`, Qwen3 `18083`, Inkling `18084` all reported `ready` with `backend=photon` before and after the run. The HTTP adapter did not own or stop these workers.

## Real triad result

Run command:

```text
THP_HTTP_TRIAD_RAW_LOG=/media/flux/Strage/LOCAL-LLM/runtime/thp-tcp-http-triad-20261213-r3.raw.jsonl \
python3 experiments/local-llm-photon-20261210/photon-triad/http_triad.py \
  /media/flux/Strage/LOCAL-LLM/runtime/triad-http-v14-20261213-r3.json
```

Observed result:

```text
turns=9
spontaneous_accepted=0
debate_status=transport-only
commit=false
json_boundary_inferred=0
pseudo_emotion_model=0
pseudo_emotion_fallback=9
```

The same acceptance result was observed in the preceding `r2` run after a different prompt-boundary change. This is a model-boundary/schema failure, not a transport failure:

- Temper returned HTTP/TCP general prose or a `solution/protocol/status` object.
- Qwen3 returned TLS/TCP status objects with no `challenge/evidence/proposal/next_action` set.
- Inkling returned copied prompt fragments or non-schema keys such as `counter`, `consensus`, and `protocol_optimization`.
- The Harness did not invent missing semantic fields. The generated r3 TagStore contains only an empty rejected entry; no semantic UPDATE was accepted or inherited.
- All confirmation values remained unknown (`2/9`), and no stage reached acceptance.

Raw evidence and transcript are retained outside this repository at:

- `/media/flux/Strage/LOCAL-LLM/runtime/thp-tcp-http-triad-20261213-r3.raw.jsonl`
- `/media/flux/Strage/LOCAL-LLM/runtime/thp-tcp-http-triad-20261213-r3.bin`
- `/media/flux/Strage/LOCAL-LLM/runtime/thp-tcp-http-triad-20261213-r3.dict.json`
- `/media/flux/Strage/LOCAL-LLM/runtime/thp-tcp-http-triad-20261213-r3.ethics.json`

## Dictionary boundary

The THP-TCP repository contains the experimental `TagStore`/`PointerDictionary` layer, but no checked-out formal Tagger/PIG common-dictionary revision was found under `/mnt/thpdoc/Develop` or `/mnt/thpdoc/Develop/cosm-shared-knowledge`. Therefore formal Tagger/PIG connection is **not verified** and is not reported as complete. The representative compression snapshot remains explicitly marked as a substitute in the Pixel evaluation.

## Stop and next safe action

- `stop_reason`: `NO_PROGRESS` for the current model-boundary route after two distinct prompt profiles (`r2`, `r3`) both produced `UPDATE=0/9`.
- `remaining_items`: model-specific schema-capable generation or a grammar-constrained endpoint; formal Tagger/PIG dictionary revision and hash; accepted UPDATE and semantic inheritance; TASK-A supervisor/autorecovery test.
- `next_safe_action`: preserve the verified wire path and raw evidence, then change only the model-boundary generation/grammar path or provide the formal dictionary revision. Do not relax UPDATE acceptance and do not synthesize semantic content in the Harness.

## Access note

The new repository SSH key was created at `/home/flux/.ssh/id_ed25519_thp_tcp_20261213.pub` (fingerprint `SHA256:i00gkRSyr641+F/QuKX1XgMS5C6BvpYXvpab66HZVIA`), but a direct GitHub SSH check still returned `Permission denied (publickey)`. Push therefore uses the already authenticated HTTPS route; the private key is not recorded here.
