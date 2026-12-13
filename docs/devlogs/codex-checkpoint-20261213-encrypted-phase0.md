WORK_ID: THP-TCP-DEV-20261213-ENCRYPTED-PHASE0 | STATUS: PARTIAL

# THP-TCP 開発Checkpoint: encrypted Phase0 frame integration

## 固定状態

- 対象: `/mnt/thpdoc/Develop/THP-TCP`
- branch: `main`
- baseline at continuation start: `27f62de4ddbfccda34d73798fa4c9728b6ca793a`
- scope: existing translator crypto work plus non-fragmented encrypted Phase0 frame boundary
- non-goal: Relay/PHOTON changes, live LLM protocol negotiation, commit/push, protocol version bump

## 今回成立した受入条件

- `SessionKeys::encrypt_phase0_frame` が token/context に結び付いた AES-GCM payload を Phase0 `F_ENC` frame として生成する。
- `SessionKeys::decrypt_phase0_frame` が Phase0 frameを復号し、暗号化されていないframeを拒否する。
- 復号後の payload と token が往復一致する。

## 検証証拠

- `cargo fmt --all -- --check`: PASS
- `cargo test --workspace`: PASS, 16 tests / 0 failures
- `cargo clippy --workspace --all-targets -- -D warnings`: PASS
- `python3 tests/interop/score_thp_tcp.py`: PASS, 6/6 cases
- `python3 tests/interop/verify_bootstrap_vectors.py tests/interop/bootstrap_vectors.json`: PASS, 4/4 vectors
- `git diff --check`: PASS

## 未完了

- `F_ENC` と `F_CONT` を組み合わせたfragmentごとのAEAD送受信経路は未実装・未検証。
- Rust以外の第三者decoderによるcrypto wire-level相互接続は未実施。
- 既存作業ツリーの変更を含むcommit/pushは未実施（明示許可なし）。

## 状態

- stop_reason: `DONE_CONDITION_MET`
- このCheckpointは暗号化された非fragment Phase0 frameの作業単位完了を記録する。THP-TCP全体の完成宣言ではない。
- 次の安全な作業: encrypted fragmentationのwire fixtureを固定し、独立decoderで照合する。
