# COSM-Lang リポジトリ棚卸し v1

基準: `fd5bcfeafd6b657d88569bca6997301f751feda6`、棚卸し日: 2026-12-15 JST

以下の件数は、COSM-Lang整理文書を追加する直前の作業ツリーを測定した値
である。整理後に追加した`docs/cosm-lang/`の9文書は、この表の測定値へ遡及して
加算していない。

## 規模

| area | tracked files | worktree files | 役割 |
|---|---:|---:|---|
| `src/` | 4 | 4 | Rust reference translator |
| `tests/` | 11 | 11 | interop fixtures/scorers |
| `docs/` | 43 | 44 | specs/eval/devlogs（未追跡sessionを含む） |
| `experiments/` | 36 | 36 | PHOTON/PROTON/ASM/triad実験 |
| `logs/` | 36 | 37 | 保存ログ（未追跡1件を含む） |
| `Olds/` | 521 | 519 | 旧資産退避。現行正本ではない |

## 現行実装

- `src/thp_tcp_translator/src/lib.rs`: Phase0、CBOR、bootstrap、fragment、LIVE delta、PIG pack接続。
- `src/thp_tcp_translator/src/crypto.rs`: X25519/HKDF/AES-GCM、non-fragment/per-fragment path。
- `Cargo.toml`: workspace memberは`src/thp_tcp_translator`のみ。
- PIG依存: `PageIndex2GPT` git revision `fdaa073947584d38d7c50b887b6fccb1252facf8`。
- root CI workflowは存在しない。`Olds/.github/`は退避資産。

## 文書・証跡

- 現行仕様: `docs/spec/`。Normative/Proposed/Draftの区別は[COSM-Lang仕様索引](./COSM-Lang-Spec-Index-v1.md)を正とする。
- 機械辞書: `docs/spec/tables/`。Manifest v2は15ファイルをhash束ねする。
- 検証記録: `docs/eval/`、`tests/interop/`、`docs/devlogs/`。
- runtime raw evidence: 一部は`/media/flux/Strage/LOCAL-LLM/runtime/`の外部保存であり、repository内にないものは本リポジトリの存在証明ではない。

## 外部参照・依存

`experiments/local-llm-photon-20261210/src-inventory.tsv` に、PHOTON-Rebuilt、COSM-BRG-ECO/PageIndex2GPT、Strata、Goose、llama.cpp系、実験Harness、venvの所在・HEAD・dispositionを記録する。外部cloneは本repositoryへ複製せず、`/mnt/thpdoc/dev_support`またはupstreamを参照する。

直接build依存はPIG crateのみ。PHOTON、Relay、Tagger、COSM-PHはRust依存として組み込まれていない。

## 作業ツリー注意

基準commit外の未追跡 `.codegraph/`、`AGENTS.md`、`docs/sessions/` は既存作業資産であり、本整理commitへ混入させない。

本整理で追加するのは`docs/cosm-lang/`配下の9文書だけであり、上記の既存未追跡
資産とは別に扱う。
