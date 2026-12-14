# COSM-Lang 実装ロードマップ v1

これは新機能の承認ではなく、既存未完了項目を依存順に整理した台帳である。

| wave | 内容 | 状態 | 完了条件 |
|---|---|---|---|
| R0 | 名称・文書・責務整理 | このWORK | 既存正本不変、索引・棚卸し・引継ぎをcommit |
| R1 | Phase0/crypto/fragment reference | 成立 | Rust + independent vectors PASS |
| R2 | semantic definitions + compact dictionary + Manifest v2 | 成立案 | ID/意味/hash/generationの再現検証 |
| R3 | PIG profile 0 common codec接続 | 成立 | PIG revision固定、DICT_SNAPSHOT外側schema保持、tamper/binding tests |
| R4 | profile 1 PIG artifact pack | 未着手 | encoder/decoder、原本/pack/restoreの独立検証 |
| R5 | J0/C0 outer preflight | 文書のみ | unknown peer、abort、crypto transcript、THP遷移の実orchestrator試験 |
| R6 | READ/SYNC/repair実接続 | 未成立 | unknown ID、generation mismatch、再取得、ERROR状態のE2E |
| R7 | TASK-A runtime | 別案件 | 三体health、常駐、監視、復旧の実機受入 |
| R8 | TASK-B model boundary | 別案件 | 実Ghost、UPDATE受理理由、意味継承、再取得照合 |
| R9 | common SIMD/GPU kernel | 保留 | PIG/THP重複なしの共通crate/ABIと実測 |

各waveは完了条件を満たした時点で停止する。PHOTON最適化、repo rename、COSM-PH/Relay/Tagger/PIG移管はこの整理案件の後続・別案件であり、R0に混ぜない。
