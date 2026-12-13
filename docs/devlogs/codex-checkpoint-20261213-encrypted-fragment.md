WORK_ID: THP-TCP-DEV-20261213-ENCRYPTED-FRAGMENT | STATUS: PARTIAL

# THP-TCP 開発Checkpoint: encrypted fragment wire path

## 固定状態

- 対象: `/mnt/thpdoc/Develop/THP-TCP`
- branch: `main`
- predecessor: `7b5e6d72a6172b9a29488f957ca28ff9c32ce861`
- scope: per-fragment AES-GCM for `F_ENC|F_CONT` and independent decoder verification
- non-goal: PHOTON runtime changes, model quality claims, commit/push of unrelated work

## 今回成立した受入条件

- fragment data is encrypted independently while the 19-byte `FRAG_HDR` remains cleartext.
- each encrypted fragment carries its own nonce sequence and authenticates token, flags, plaintext length, context, and key id.
- ordered fragment decryption reassembles the original logical payload.
- authentication failure does not commit any receiver nonce state.
- generated Rust frames are decoded by an independent Python X25519/HKDF/AES-GCM verifier.

## 検証証拠

- `cargo fmt --all -- --check`: PASS
- `cargo test --workspace`: PASS, 18 tests / 0 failures
- `cargo clippy --workspace --all-targets -- -D warnings`: PASS
- `python3 tests/interop/verify_encrypted_fragment_vectors.py tests/interop/encrypted_fragment_vectors.json`: PASS, 14 fragments
- `python3 tests/interop/score_thp_tcp.py`: PASS, 6/6 cases
- `git diff --check`: PASS before staging

## 未完了

- 三体によるTHP-TCP実会話、UPDATE受理0/9原因、Tagger/PIG正式辞書接続は別作業単位。
- 順序付きwire pathを実装したため、欠落・順序逆転・再送ポリシーの実transport試験は未実施。
- SSH鍵登録後のSSH経路は未確認。HTTPS経路は既にpush成功済み。

## 状態

- stop_reason: `DONE_CONDITION_MET`
- このCheckpointは暗号化fragment作業単位の完了を記録する。THP-TCP全体の完成宣言ではない。
- 次の安全な作業: 三体実会話の実経路を固定し、モデル出力とHarness補完値を分離してUPDATE受理理由を採取する。
