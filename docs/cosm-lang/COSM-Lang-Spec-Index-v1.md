# COSM-Lang 現行仕様索引 v1

基準commit: `fd5bcfeafd6b657d88569bca6997301f751feda6`

## 現行Normative

| 分類 | 正本 | 状態 |
|---|---|---|
| Admission | `docs/spec/THP-TCP-v1.0.3-Addendum.md` | Normative |
| Fragment/crypto/bootstrap | `docs/spec/THP-TCP-v1.0.2-Addendum.md`、`v1.0.1-Addendum.md` | Normative |
| Phase0 | `docs/spec/THP-TCP-Phase0-Frame+Flags-v1.0.md` | Normative |
| CBOR fields | `docs/spec/THP-TCP-CBOR-FieldTables-v1.0.md` とJSON | Draft/Normative |
| AES-GCM assumptions | `docs/spec/THP-TCP-AESGCM-KeyMgmt-v1.0.md` | Draft/Normative |
| AI contract | `THP-TCP-AI-Harmony-Contract-v1.0.md` | Normative |
| READ/SYNC/LIVE model | `THP-TCP-Three-Layer-Model-v1.0.md` | Normative |
| User boundary | `THP-TCP-User-Bridge-v1.0.md` | Normative |
| AI guidance | `THP-TCP-AI-Guidance-v1.0.md` | AI-facing guidance |

## Proposed / experimental

- `THP-TCP-Preflight-JSON-v1.md`: J0/C0 outer negotiation, no Phase0 change、orchestrator未実装。
- `THP-TCP-PIG-AI-EFFICIENCY-v2.md`: ID/meaning hash binding、PIG profile 0接続、profile 1未実装。
- `tables/thp-tcp-pig-dictionary-manifest-v2.json`: 15-file manifest、`protocol_spec_hash=1ff2f24244122c0a9ef794f1ed4dcdf14bd18ab53ad11a4b6e34b794dbb16260`。
- `tables/thp-tcp-semantic-definitions-v1.json` / `semantic-dictionary-v2.json`: complete definitionsとcompact ID列。
- `THP-TCP-Nickname-Addressing-v1.0.md`: Draft (normative-ready)。
- `THP-TCP-PHOTON-Execution-Architecture-draft.md`: experimental draft。

## Historical / non-normative

- `THP-TCP-Draft.md`: initial MVP draft。v1.0.2以降と矛盾するframe記述は現行正本ではない。
- `docs/devlogs/`: design history/checkpoints。過去の状態を改変しない。
- `experiments/`: PHOTON/PROTON/triad/PIG hypothesisの実験資産。成功部品をCOSM-LangP成立とみなさない。
- `logs/`: exchange/evaluation evidence。protocol specではない。
- `Olds/`: 旧AI-TCP/KAIRO等の退避資産。現行仕様ではない。

## Machine-readable sources

- fixed tokens: `tables/thp-tcp-fixed-tokens-v1.0.1.json`
- CBOR fields: `tables/thp-tcp-cbor-fields-v1.0.json`
- Phase0 flags: `tables/thp-tcp-phase0-flags-v1.0.json`
- nickname fields: `tables/thp-tcp-nickname-fields-v1.0.json`
- PIG manifest/dictionary: `tables/thp-tcp-pig-dictionary-manifest-v2.json`、`semantic-*.json`

## Conflict resolution

同一事項が複数資料にある場合、後発のNormative Addendum、対応machine table、実装試験の順で照合する。ログ、Draft、外部README、モデル出力は仕様権限を持たない。

ルート`README.md`は入口の概説であり、既存の初期例・予約領域の説明を含む。
個別のwire、CBOR、crypto、admissionの判定は、上表の現行正本と対応する
machine-readable tableを優先する。ルートREADMEの概説を新しいwire契約や
改名の根拠にはしない。
