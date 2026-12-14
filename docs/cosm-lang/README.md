# COSM-Lang 整理索引

Status: `REORGANIZATION / NO-WIRE-CHANGE`

基準commit: `fd5bcfeafd6b657d88569bca6997301f751feda6`

このディレクトリは、既存THP-TCP成果を改名・移動せずにCOSM-Lang体系へ索引化する。既存の仕様、Addendum、辞書、ログ、検証記録は従来パスを正本として保持する。

## 名称

| 新名称 | 役割 | 現リポジトリとの関係 |
|---|---|---|
| COSM-Lang | AI汎用言語体系全体 | 整理上の上位名称 |
| COSM-LangP | 言語仕様・通信プロトコル | 既存THP-TCPの後継名称。crate/token/URLは未変更 |
| COSM-PH | COSM-OSの共同作業Harness | 本リポジトリ外。実験Harnessとは責務を分離 |
| Tagger | COSM-OS機能 | 本リポジトリ外。辞書接続点のみ記録 |
| PIG | BRG-ECO構成要素 | 外部Rustcrateをrevision固定で利用 |

## 文書入口

- [基本設計](./COSM-Lang-Basic-Design-v1.md)
- [COSM-LangP詳細設計](./COSM-LangP-Detailed-Design-v1.md)
- [実装ロードマップ](./COSM-Lang-Implementation-Roadmap-v1.md)
- [現行仕様索引](./COSM-Lang-Spec-Index-v1.md)
- [実装・検証状態](./COSM-Lang-Implementation-Status-v1.md)
- [責務・接続境界](./COSM-Lang-Responsibility-Boundaries-v1.md)
- [リポジトリ棚卸し](./COSM-Lang-Repository-Inventory-v1.md)
- [ADMIN引継ぎ](./COSM-Lang-ADMIN-Handoff-20261215.md)

## 正本優先順位

1. この索引が指定する現行Normative文書
2. v1.0.3 → v1.0.2 → Phase0/CBOR/Cryptoの順で成立するAddendum・field table
3. AI Harmony / Three-Layer / User Bridgeの境界仕様
4. PIG・preflight・意味辞書の提案文書（状態表示を必ず確認）
5. 実装、fixture、evaluation、開発ログ
6. `Olds/` の退避履歴

`THP-TCP-Draft.md`、開発ログ、実験コードは履歴・設計資料であり、後発のNormative Addendumと矛盾する箇所は現行Addendumを優先する。旧ファイルの改名・移動・書換えは行わない。

## 現在の受入境界

- Phase0 wire、固定Token、deterministic CBOR、AES-256-GCM、fragment、READ/SYNC/LIVEは既存契約を維持。
- PIG profile 0の共通Rustcodec接続は実装・検証済み。
- profile 1、汎用J0/C0 orchestrator、実PHOTON Ghost E2E、未知ID修復E2E、SIMD/GPU接続は未完了。
- COSM-Langに恒久的な最終完成を設定しない。
