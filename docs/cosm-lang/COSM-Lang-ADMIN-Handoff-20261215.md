# COSM-Lang ADMIN引継ぎ 2026-12-15

WORK_ID: `COSM-LANG-REORG-001`

## 1. 現行設計の確定事項

既存THP-TCPは、Phase0 frame、fixed Token、deterministic CBOR、HELLO/bootstrap、READ/SYNC/LIVE、fragment、AES-256-GCMを中核とするAI-to-AI semantic exchange layerである。COSM-LangPはその後継名称であり、基準commit時点ではrepository、crate、URL、wire識別子を変更していない。

意味は共有辞書とhashで束ね、LIVEは既知ID＋deltaを優先する。PIGは原本・派生pack・復元・検索、TaggerはCOSM-OS側の正規化・属性識別、PHOTON/COSM-PHは実行・Harnessであり、所属と接続を分離する。

## 2. 12月10日以降の重要変更

| commit | 変更 | 理由 |
|---|---|---|
| `d38e16c` | PHOTON/PROTON実験、履歴、provenanceを移管 | 実験をTHP wire正本から分離して保存 |
| `8be71d8` | Pixel圧縮仮説を記録 | 可逆性・辞書外出しを実測対象化 |
| `d07b633` | QOIを評価 | Pixel候補を実測し、既定codecとは分離 |
| `251536e` | TASK-A/TASK-Bを分離 | runtime healthと意味研究を混同しないため |
| `d747fae` | Phase0 bootstrap/crypto/interopを追加 | deterministic wireと暗号境界を固定 |
| `25fc189` | encrypted fragmentを追加 | F_ENC|F_CONTの独立検証を成立 |
| `e911782` | PHOTON triad boundary evidence | 輸送成立と意味受理を分離。UPDATE 0/9を記録 |
| `fd5bcfe` | PIG意味定義とpack接続を整理 | ID・意味hash・Manifestの責務を結合 |

参照: `docs/devlogs/`、`docs/eval/`、各commitのdiff。

## 3. Qwen4レビュー

Qwen4は、意味定義とcompact IDのhash graphについて、Manifest自己参照を避ける方式を支持した。反映内容は次のとおり。

- flat definitionsに`semantic_definition_hash`を付与。
- dictionaryはdefinitions hashだけを参照し、Manifest hashを逆参照しない。
- Manifest v2がprofile、definitions、dictionary、preflight、既存wire tableを束ねる。
- J0/C0/T0/D0/L0の段階失敗を明示し、hash改変、重複ID、将来ref循環を拒否条件化。

未解決として、PIG全体crate依存はbuild依存を太らせるため、第二利用者または依存分岐が発生した時点で独立common crateへ抽出する候補を残した。

## 4. TASK-A / TASK-B現在地

| 案件 | 現在地 |
|---|---|
| TASK-A 三体安定稼働 | 過去にPHOTON worker 3体のhealth/輸送実績あり。現在の常駐・監視・自動復旧受入は未確認 |
| TASK-B 言語研究 | wire/bootstrap/暗号/fragment、辞書hash、PIG profile 0接続は成立。実Ghostの意味受理・未知ID修復・READ/SYNC/LIVE E2Eは未成立 |

## 5. UPDATE受理0/9

`docs/devlogs/codex-checkpoint-20261213-task-b-triad.md` とcommit `e911782`に記録された直近結果は、turn 9、transport成立、spontaneous accepted 0/9、model output schema不成立である。Temper/Qwen3/InklingはHTTP/TCP/TLS等の自由文・別キー・コピー断片を返し、Harnessは不足意味を補完しなかった。したがって主因はtransportではなく、モデル境界のschema生成／受理条件である。受理緩和や補完値による成功偽装はしていない。

## 6. 現在進行中・未commit

この整理着手時点の基準commitは`fd5bcfe`。既存未追跡 `.codegraph/`、`AGENTS.md`、`docs/sessions/` は別作業資産であり、本WORKの成果へ混入させない。COSM-Lang整理文書の追加差分だけを次commit対象とする。

## 7. 改名の影響範囲

本WORKではrepository renameを行わない。将来改名する場合は、Git remote URL、Cargo package/crate、git dependency revision、README/spec URI、Manifest登録path/hash、CI workflow、外部clone、Relay/MCP参照、ログの再現コマンドを全検索し、互換aliasまたは移行commitを先に用意する必要がある。fixed Token、CBOR field key、hash、既存ログのpathは名称変更の都合で変更しない。
