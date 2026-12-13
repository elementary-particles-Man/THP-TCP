WORK_ID: THP-TCP-DEV-20261213-BOOTSTRAP-FRAME | STATUS: PARTIAL

# THP-TCP 開発Checkpoint: bootstrap frame boundary

## 固定状態

- 対象: `/mnt/thpdoc/Develop/THP-TCP`
- branch: `main`
- baseline at continuation start: `27f62de4ddbfccda34d73798fa4c9728b6ca793a`
- scope: existing translator worktree changes plus bootstrap CBOR-to-Phase0 frame boundary
- non-goal: Relay/PHOTON changes, live LLM orchestration, commit/push, protocol version bump

## 今回成立した受入条件

- `BootstrapMessage` により HELLO / HELLO_ACK / DICT_SNAPSHOT / DICT_ACK をPhase0 frameへ束ねられる。
- 完全なbootstrap frameを token と payload codec の組として復元できる。
- bootstrap frameの暗号化・fragment flagを未復号のまま受理しない。
- fragmentされたDICT_SNAPSHOTを `Phase0 decode -> reassemble -> bootstrap decode` で復元できる。
- `key_id_hint` をnormative CBOR field tableどおりキー64で符号化・復号する。
- AES-GCM key management文書のHELLO/HELLO_ACK追加キーをCBOR field tableと整合させた。
- Rust実装に依存しない固定CBOR/Phase0 vector verifierで4種類のbootstrap frameを照合できる。

## 検証証拠

- `cargo fmt --all -- --check`: PASS
- `cargo test --workspace`: PASS, 15 tests / 0 failures
- `cargo clippy --workspace --all-targets -- -D warnings`: PASS
- `python3 tests/interop/score_thp_tcp.py`: PASS, 6/6 cases
- `python3 tests/interop/verify_bootstrap_vectors.py tests/interop/bootstrap_vectors.json`: PASS, 4/4 vectors
- `git diff --check`: PASS

Cargoはworkspace resolverについて既存のwarningを出すが、今回のscopeでは変更していない。

## 未完了

- 既存作業ツリーにあるcrypto実装の第三者実装とのwire-level相互接続は未実施。
- F_ENCかつF_CONTのfragmentごとのAEAD送受信経路は未実装・未検証。
- Relay/PHOTON/実LLM三体との実通信は未実施。
- bootstrap vector verifierは固定fixtureの検証であり、第三者実装との通信試験ではない。
- Commit/Push: NOT_RUN（明示許可なし）。

## 状態

- stop_reason: `DONE_CONDITION_MET`
- このCheckpointはbootstrap frame boundaryの作業単位完了を記録する。THP-TCP全体の完成宣言ではない。
- 次の安全な作業: encrypted fragmentationの実wire形状を固定した独立fixtureと、Rust以外のdecoderによる照合。
