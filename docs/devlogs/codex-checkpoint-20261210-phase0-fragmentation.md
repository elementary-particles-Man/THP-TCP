WORK_ID: THP-TCP-DEV-20261210-PHASE0-CODEC | STATUS: PARTIAL

# THP-TCP 開発Checkpoint: Phase0 codec + LIVE CBOR

## 固定状態

- 対象: `/mnt/thpdoc/Develop/THP-TCP`
- branch: `main`
- baseline/HEAD at start: `27f62de4ddbfccda34d73798fa4c9728b6ca793a`
- scope: `src/thp_tcp_translator/src/lib.rs` のPhase0 frame decode、CONT分割・再構成、LIVE_STATE_DELTA deterministic CBOR
- non-goal: Relay変更、PHOTON変更、HELLO/DICT実装、AES-GCM実装、仕様変更
- reference: `docs/spec/THP-TCP-v1.0.2-Addendum.md` と `docs/spec/tables/thp-tcp-phase0-flags-v1.0.json`

## 成立した受入条件

- Phase0 `[TOKEN:u8][FLAGS:u8][LEN:u16be][PAYLOAD]` のencode/decode往復
- LENと実バイト数の不一致拒否
- 未定義flags、および `F_LAST` 単独の拒否
- `max_datagram` 内のfragment生成
- CONT fragment header `[msg_id:16][part_no:u8][part_total:u8][orig_token:u8]`
- fragment tokenを`UPDATE (0x13)`、最終片だけ`F_LAST`として生成
- 欠片欠落、重複、metadata不一致の拒否
- 再構成後にoriginal token、暗号化flag、message id、payloadを復元
- LIVE_STATE_DELTAのinteger-key canonical CBOR map encode/decode
- `state_id`を仕様表どおりbytesとして保持
- non-canonical integer encodingの拒否

## 変更

- `src/thp_tcp_translator/src/lib.rs`
  - `Phase0Frame`, `FragmentHeader`, `ReassembledMessage`
  - `decode_phase0_frame`
  - `fragment_phase0_message`
  - `reassemble_phase0_fragments`
  - flags/fragment validation errors
  - LIVE_STATE_DELTA CBOR encoder/decoder
  - malformed affect入力をpanicさせないResult伝播
  - `src/thp_tcp_translator/src/main.rs` のstate_id bytes対応
  - 正常・境界・欠落・重複・CBOR canonical性テスト5件

## 検証証拠

- `rustfmt --edition 2024 --check src/thp_tcp_translator/src/lib.rs`: PASS
- `cargo check --workspace`: PASS
- `cargo clippy --workspace --all-targets -- -D warnings`: PASS
- `cargo test --workspace`: PASS, 8 unit tests / 0 failures
- `python3 tests/interop/score_thp_tcp.py`: PASS, 6/6 cases
- `git diff --check`: PASS
- `cargo fmt --all -- --check`: PASS

## 未完了

- HELLO / DICT_SNAPSHOT / DICT_ACKのCBOR実装は未着手。
- AES-256-GCM/X25519/HKDFは未着手。既存仕様の鍵管理条件を先に再確認する。
- Phase0 codecの独立interop fixture接続は未着手。現時点はRust unitと既存Python scorerの別系統検証。
- Commit/Push: NOT_RUN（この作業単位では明示許可なし）。

## 停止条件

- `stop_reason: DONE_CONDITION_MET`
- このCheckpointはPhase0 codecとLIVE CBOR単位の完了を記録する。THP-TCP全体の完成宣言ではない。
- 次の安全な作業: `THP-TCP-DEV-20261210-CBOR-BOOTSTRAP` としてHELLO/DICT_SNAPSHOT/DICT_ACKのnormative CBOR実装を行う。
