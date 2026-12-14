# COSM-Lang 責務・接続境界 v1

## 所属と接続

| 系列 | 所属 | 本案件の扱い | 接続点 |
|---|---|---|---|
| COSM-Lang / COSM-LangP | 言語・protocol体系 | 本リポジトリで整理 | wire、dictionary、admission、audit refs |
| COSM-PH | COSM-OS共同作業Harness | 再開発・移管対象外 | Worker request/response、task state |
| Relay | COSM-OS配送・監視 | 再開発対象外 | task delivery/status/report |
| PHOTON | 推論実行architecture/backend | 再開発・名称変更対象外 | native/PHOTON worker adapter |
| Tagger | COSM-OS機能 | 再開発・移管対象外 | normalized attributes/candidate/unknown/contradiction |
| BRG-ECO/PIG | 記憶・圧縮・供給 | 再開発・移管対象外 | source identity、pack、restore、search |
| User Bridge | 外部user boundary | THP specで境界のみ保持 | goal/constraints/result/audit ref |

## 禁止する混同

- PHOTON workerのhealthをCOSM-LangPの意味受理とみなさない。
- Relayの配送完了をworker実行完了とみなさない。
- PIGの圧縮率をLIVE wire効率とみなさない。
- Taggerの候補・観測・推論を意味辞書の確定IDへ黙って昇格しない。
- Harnessの補完値・疑似感情・倫理フィールドをモデル自身の発話証拠とみなさない。

## 既存実験資産

`experiments/local-llm-photon-20261210/proton-harness/` と
`proton-platform/` は、COSM-PH/PHOTON本体の移管ではなく、THP-TCP接続境界を記録した実験資産である。上流リポジトリのlicense、モデル重量、source historyはそれぞれの正本に残す。
