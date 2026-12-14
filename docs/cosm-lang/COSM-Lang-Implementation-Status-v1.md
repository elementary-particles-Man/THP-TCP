# COSM-Lang 実装・検証状態 v1

基準commit: `fd5bcfeafd6b657d88569bca6997301f751feda6`

## PASS / 実装済み

| 対象 | 根拠 |
|---|---|
| Phase0 frame/flags/CBOR/bootstrap | Rust workspace tests、bootstrap vectors 4/4 |
| AES-GCM non-fragment | Rust crypto tests |
| AES-GCM encrypted fragment | Rust tests、Python independent decoder 1 vector / 14 fragments |
| READ/SYNC/LIVE fixture | interop cases 6/6（fixture/scorer） |
| PIG profile 0 pack | PIG commit `fdaa073`、PIG 25 tests、THP接続2 tests |
| semantic definition binding | definitions/dictionary/Manifest v2 hash検証 |
| repository audit | `COSM-Lang-Repository-Inventory-v1.md` |

## PARTIAL / 実験・提案

- J0 generic JSON → C0 crypto → COSM-LangPの順序は文書化済みだが、汎用orchestratorは未実装。
- PIG profile 1（CompressionStore/zstd artifact pack）は未実装。
- PHOTON/PROTON/ASMは実験資産。COSM-PHの正式実装・安定runtimeの証明ではない。
- Manifest v2は意味定義を束ねる提案正本であり、既存wire仕様のversion bumpではない。

## NOT_RUN / 未成立

- 実PHOTON Ghost間のCOSM-LangP自律通信。
- 未知ID・世代不一致のREAD/SYNC/repair実E2E。
- 3体安定常駐・監視・自動復旧の現在実機受入。
- `UPDATE=0/9` のモデル境界を越えた自発的意味受理。
- SIMD/HIP/Vulkan/GPGPU共通演算核。

## 検証コマンド

基準時点で確認済み:

```text
cargo fmt --all -- --check
cargo test --workspace --locked
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo build --release --locked
python3 tests/interop/verify_bootstrap_vectors.py
python3 tests/interop/verify_encrypted_fragment_vectors.py
```

試験PASSは、その試験の受入条件だけを示す。部品PASSをCOSM-Lang全体の完成とは扱わない。
