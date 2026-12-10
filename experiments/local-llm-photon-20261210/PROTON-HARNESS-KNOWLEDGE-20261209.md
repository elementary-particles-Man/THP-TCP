# PROTONハーネス統合ナレッジ

作成日: 2026-12-09
作業領域: `/media/flux/Strage/LOCAL-LLM`
目的: `yasakani`の実装知見とMicrosoft Copilot Studioのハーネス概念を、PROTONアーキテクチャの設計・検証へ取り込むための参照記録。

## 1. 参照元と境界

### YASAKANI

- URL: <https://github.com/yasakani-dev/yasakani>
- ローカル参照 clone: `/mnt/thpdoc/dev_support/yasakani`
- 参照 revision: `0f75029314a60c2d8e2a2bd55ee4f4d336cea1fb`
- revision: `quickstart: the engine zip of 0.7.3`
- ライセンス: Apache License 2.0（`LICENSE`、`NOTICE`）
- 参照 provenance: 2026-12-09 に GitHub `main` から shallow clone。外部リポジトリのソースは変更していない。

### Microsoft

- URL: <https://learn.microsoft.com/ja-jp/microsoft-copilot-studio/harnesses-overview>
- 取得方法: TinyFish `fetch_content`
- 取得日: 2026-12-09
- 位置付け: 実装コードではなく、エージェントとモデルの間に置くランタイム・ハーネスの公式概念資料。

### THP-TCP

- URL: <https://github.com/elementary-particles-Man/THP-TCP>
- ローカル参照 clone: `/mnt/thpdoc/dev_support/THP-TCP`
- 参照 revision: `27f62de4ddbfccda34d73798fa4c9728b6ca793a`
- ライセンス: GNU AGPL-3.0（`LICENSE`）。ソースはLOCAL-LLMへコピーせず、公開仕様に基づく相互運用adapterのみを作る。
- 取り込む境界: 初回JSON bootstrap、保持hash照会、READ/SYNC/LIVE、固定token、deterministic CBOR、Phase0 frame、fragmentation。
- 位置付け: LLM間の意味交換層。PROTON-ILPはTHP-TCPを置換せず、そのdomain payload意味プロファイルになる。

### COSM-KAIRO

- URL: <https://github.com/elementary-particles-Man/COSM-KAIRO>
- ローカル参照 clone: `/mnt/thpdoc/dev_support/COSM-KAIRO`
- 参照 revision: `819ed2472f3d5813b7e971c62df8d1b243bab080`
- ライセンス: repository `LICENSE`を正とする。外部ソースはLOCAL-LLMへコピーせず、完成済み実装の境界を参照する。
- 既存境界: `kairo-core`（監督契約）、`kairo-net`（THP-TCP/KAIRO-BURST frame routing）、`kairo-sec`（verdict decision）。
- KAIRO-BURST: `Header → Data(1KB) → Footer → 4KB commit`。PROTONはこれを再実装せず、commit済みlogical payloadのadapterだけを持つ。

### PHOTON Rebuilt

- URL: <https://github.com/kiyo2010/Fujitsu-Kozuchi-PHOTON-Rebuilt-Ver>
- ローカル対象: `/media/flux/Strage/LOCAL-LLM/src/PHOTON-Rebuilt`
- 参照 revision: `91f11038448b3ac8b8e5de22442bdb78f9d6144a`
- ライセンス境界: PHOTON Rebuiltの非商用・無償利用条件、llama.cpp、各モデルの個別ライセンスを維持する。
- 実装: `.photon` container、Shino Engine worker、Gemma4 chat framing、Inkling互換経路、portable HierGenが現地にある。
- 実在確認: Qwen3の完成済み`.photon`。Gemma4本体`.photon`とInklingの`.photon`は未生成。
- 追加: `photon_triad.py` と `configs/thp-tcp-triad.example.json`。source GGUF → PHOTON conversion（native compatibility check、sidecar探索／校正、bundle SHA-256検証）を先に行い、3 peerをPHOTON workerとして束ね、初回JSON bootstrap後にPROTON/THP-TCP binary envelopeでレビューを回す。全sourceを事前確認し、欠損時は変換も起動もfail-closed。

### 重要な境界

- この文書は技術吸収の設計記録であり、現時点でYASAKANIのソースコードをLOCAL-LLMへコピー・移植していない。
- Microsoft文書からは概念と責務分離だけを取り込む。文書本文、Microsoft固有の実装、課金・サービス依存はPROTONへコピーしない。
- YASAKANIコードを移植する場合は、Apache-2.0の著作権・NOTICE・変更表示を保持し、採用ファイルごとにrevisionとSHA-256を記録する。
- モデル重み・秘密鍵・既存の正式公開物・既存エンジンは変更しない。

## 2. YASAKANIから吸収する技術

### 2.1 推論制御面と実行面を分離する

YASAKANIは、Python側を要求の正規化・会話状態・ツール・スケジューリング・資源計画に限定し、GPUの内側のループはC++/CUDA/HIPのネイティブ実装に閉じ込めている。

PROTONでは次の3層に分ける。

1. `proton-harness`: ユーザー、エージェント、ワークスペース、ツール、承認、会話履歴。
2. `proton-control`: モデル選択、資源計画、状態・キャンセル・スケジューラ、API変換。
3. `proton-runtime`: PHOTON/llama.cpp/HIP/Vulkan/CPUなどの推論バックエンド。

モデル固有のテンソル処理は `proton-runtime` に置き、ハーネスやAPI層から直接モデル固有分岐を増やさない。

### 2.2 共通推論コアとモデルファミリDialect

YASAKANIの `python/yasakani/core/` と `families/` の分離がPROTONに適用できる。

- 正規型: `ChatParams`、使用量、停止条件、エラー、コンテキスト長。
- `ModelRegistry`: モデル検出、能力ビット、メモリプロファイル、モデル仕様。
- `ModelDialect`: プロンプト、チャットテンプレート、ストリーム解釈、ツール制約、reasoning bridge。
- `EngineAdapter`: `prefill`、`token_step`、検証、truncate、vision、draftの能力差を吸収。
- モデルファミリ: Inkling、Qwen、Qwen4、Gemmaを宣言的に登録。

PROTONのInkling実装は、最初から `inkling2_loop` 専用処理をハーネス本体へ埋め込まず、`InklingDialect` と `InklingBackendAdapter` に閉じ込める。

### 2.3 12段階のターンFSM

YASAKANIの `TurnOrchestrator` は、要求を次の状態へ明示的に進める。

`INIT → PREPARE → PREFILL → THINK_FREE → THINK_BRIDGE → ANSWER_FREE → CONSTRAINED → TOOL_FALLBACK → TOOL_INLINE_CONSTRAINED → ROLLBACK_SYNC → FLUSH → FINALIZE → DONE`

PROTONでは各遷移に以下を必須記録する。

- 入力トークン数、コンテキスト位置、選択モデル、バックエンド。
- reasoning/tool/answerの境界。
- draft候補数、受理数、reject位置。
- tool実行・承認・失敗・再試行・ロールバック。
- 出力の終了理由、使用量、エラーコード。

状態を文字列や暗黙のフラグだけで持たず、遷移表と不変条件で検証する。

### 2.4 12段階FSMをさらにPROTONハーネスへ拡張する

Microsoft資料では、ハーネスはモデルを呼ぶ時点、送信コンポーネント、応答解釈、ツール呼び出し、失敗回復を担当するランタイムと定義される。
この責務をPROTONのFSMへ追加する。

- `H0_SCOPE`: ワークスペース、読み書き範囲、外部通信、承認モードを確定。
- `H1_PLAN`: 目的を実行可能なステップへ分解。
- `H2_KNOWLEDGE`: ローカル知識・ファイル・モデル能力を選択。
- `H3_INFER`: `TurnOrchestrator`で推論。
- `H4_TOOL_GATE`: ツールの許可、引数、対象、結果サイズを検査。
- `H5_RECOVER`: リトライ、代替経路、状態復元、または人間へのエスカレーション。
- `H6_AUDIT`: 結果・根拠・差分・検証記録を保存。

推論FSMとハーネスFSMを一つの巨大な状態機械にせず、ハーネスが推論ターンを呼び出す構造にする。

### 2.5 データ駆動モデルカタログと資源計画

YASAKANIは `models_catalog.json` を単一のモデル定義源とし、モデルのrevision、ハッシュ、メモリ定数、コンテキスト上限、sidecar、能力を共有している。

PROTONのカタログに持たせる項目:

- `model_id`、アーキテクチャ、形式（GGUF/PHOTON/YSKN等）。
- source URL、revision、SHA-256、ライセンス、変換 provenance。
- テキスト・画像・ツール・reasoning・draft・truncate・streaming能力。
- GPU VRAM、ホストRAM、KV cache、sidecar、context別の最低予算。
- CPU/Vulkan/HIP/ROCmの対応状況と、実機検証済みかどうか。

資源計画は「モデルが載るか」だけでなく、以下を同時に解く。

- 重み、KV cache、vision tower、draft、prefill scratch、会話スナップショット。
- 並列slot数、コンテキスト長、ホストRAM退避。
- VRAM余白を確保してからdraftやwide-copyを有効化。
- RX 7600 XTのような16 GiBカードでは、モデルファイルサイズと実行時ピークを別に扱う。

### 2.6 C99 ABIと能力ビット

YASAKANIの `yskn_v2_abi.h` は、Pythonとネイティブエンジンの境界をversioned C99 ABIで固定している。

PROTON ABIで採用する考え方:

- ABI versionと各structの`struct_size`を必須化。
- status/errorを整数と最後のエラー文字列で取得可能にする。
- `CAP_TRUNCATE`、`CAP_VERIFY`、`CAP_CANCEL`、`CAP_SPECULATIVE`、`CAP_PREFIX_CACHE`、`CAP_VISION`、`CAP_HIP`、`CAP_VULKAN`等をビットマスクで公開。
- capabilityの有無を見てから要求を構成し、未対応機能を実行時クラッシュへ流さない。
- ABI parityをヘッダ、C++ export、Python bindingの3者で自動検査する。
- hot pathではvirtual dispatchを使わず、ABIは制御面だけに限定する。

### 2.7 ファイル形式と検証可能性

YASAKANIの`.yskn`は、マジック、version、64-bit header length、全体長、JSON header、aligned parts、CRCを持つ。
Inkling version 2では、NVFP4/MXFP8/BF16のpartを4,096-byte境界に置き、partごとのCRCを検証する。

PROTONのモデルアーティファクトも、少なくとも次を持つ。

- magic、format version、header length、file length。
- model/source/revision/license/converter metadata。
- tensor/sidecarの論理shape、encoding、offset、size、checksum。
- 起動時のヘッダ・全体長・part checksum検証。
- `info`、`verify`、`selfcheck`をGPU無しでも実行可能にする。

GGUFを直接使う場合でも、PHOTON変換前の入力アーティファクトと、変換後sidecarのハッシュを別々に記録する。

### 2.8 量子化・メモリ帯域・KV cache

YASAKANIの技術上の中心は、圧縮した重みを展開して巨大な一時行列を作るのではなく、読み出しながらGPUで計算することにある。

吸収する原則:

- ベンチマークをFLOPSだけでなく、重み読込bytes、メモリ帯域、kernel起動数で分析。
- 量子化形式とkernelの読み取り順を同時設計。
- 行数M=1、M=2..8、wide passで別kernelを使う。
- Hadamard/回転、table lookup、int8入力、整数累積などは品質・決定性テストと対にする。
- KV cacheはモデルfamilyを越えてcodecを共有し、誤差と出力差を別に計測する。

### 2.9 先読み、DFlash、copy、wide validation

YASAKANIの先読みは「draftが結果を決める」のではなく、draftを本体モデルが一括検証し、本体が選んだtokenだけを確定する。

PROTONへ取り込むもの:

- draft、verify、commitを別操作に分ける。
- fixed seedを位置・token・streamに結び、draft有無で本体出力を変えない。
- 受理token数、reject位置、draft latencyをtelemetryへ出す。
- prompt中の既出4-token索引によるcopy候補。
- 編集置換の再利用は確定tokenだけから学習し、上限・失敗後cooldownを持つ。
- wide passは起動時に狭いpassとbit/数値比較し、速い幅だけを有効化。
- 正しさが崩れたらwide/draftを閉じて安全なM=1/M=16経路へ戻す。

### 2.10 Prefix cache、状態リング、rollback

YASAKANIは会話の長い共通prefixをホストRAMのLRU indexで追跡し、ネイティブ側では自然なchunk境界の状態を保存してtruncate/rollbackする。

PROTONでは:

- prefix cacheのテレメトリと実際のnative stateを混同しない。
- snapshotはmodel id、weights fingerprint、tokenizer fingerprint、position、state version、CRCを含める。
- restore前にfingerprintを検査し、違えばfail-closedで再prefill。
- 余分なGPU VRAMを前提にせず、必要ならhost-pinned memoryへ退避する。
- クライアント切断時もエンジン状態を破壊せず、明示的にcommit/resetする。

### 2.11 Schedulerと並列slot

YASAKANIの`SlotScheduler`は、要求をslotへ割り当て、最長prefixを優先し、制約付きlogitsをexclusive carrierで直列化する。

PROTONの初期実装は`parallel=1`を基準にし、次の条件を満たした後だけ複数slotを開く。

- visual input ownershipがslot間で混ざらない。
- constrained logitsの再入可能性を保証。
- cancel、client disconnect、tool call、rollbackがslot単位で閉じる。
- usage/latency/VRAMの計測がslot別に追える。

### 2.12 AMD HIP、ROCm、Vulkanの扱い

YASAKANIのCMakeには、RDNA 3/4向けHIP、gfx1100/1101/1102/gfx1200/gfx1201、ROCm device-lib path、RDNA4専用WMMA、HIP互換ヘッダがある。Qwen4、Inkling2、共通engineを同じビルド契約で扱う。

PROTONへ吸収するもの:

- `ROCM_ROOT`、`--rocm-path`、device-lib path、`--offload-arch`をビルド記録へ残す。
- gfx1102をgeneric fallbackで動かし、gfx12専用最適化を能力検出後にだけ使う。
- HIP smoke（デバイス列挙、簡単なkernel、H2D/D2H）をモデル推論前の関門にする。
- VulkanはCPU fallbackとGPU実行を明確に区別し、adapter/device/driverを記録する。
- RDNA4専用最適化は実機未検証なら「候補」と記録し、正常経路の必須条件にしない。

## 3. Microsoftハーネス概念から吸収する責務

Microsoft資料の要点は、ハーネスを「エージェント/ワークフローとモデルの間にあるruntime」と捉える点にある。ハーネスはモデル呼出しのタイミング、送信するコンポーネント、応答の解釈、ツール呼出し、失敗回復を担う。

資料で区別される3つの型をPROTONへ対応付ける。

| Microsoftの型 | PROTONでの型 | 用途 |
|---|---|---|
| Microsoft Copilot harness | `PROTON_REASONING` | 目標分解、複数ツール、ファイル処理、再試行、代替経路 |
| Customer Conversation harness | `PROTON_CONVERSATION` | 会話、ストリーミング、人間へのエスカレーション |
| Standard harness | `PROTON_RULED` | 予測可能なルール、固定経路、構造化ワークフロー |

PROTONはこの選択をモデル選択と混同しない。InklingやQwen4はbackendであり、同じモデルでも`RULED`と`REASONING`で許可するツール・予算・回復ポリシーを変えられるようにする。

## 4. PROTON統合アーキテクチャ案

```text
Client / PROTON UI / OpenAI / Anthropic
                 |
        proton-harness
  scope・approval・workspace・memory
                 |
        proton-control
 registry・resource plan・scheduler
 API dialect・telemetry・audit・FSM
                 |
        proton-runtime ABI
 PHOTON / llama.cpp / HIP / Vulkan / CPU
                 |
       Inkling2 / Qwen4 / Qwen3 / other
```

### 4.1 LLM間共通言語プロトコル（PROTON-ILP）

ハーネス間・LLM間・backend間を結ぶ共通語彙は、自然言語本文やhidden chain-of-thoughtではなく、検証可能な制御Envelopeとする。

- `HELLO`、`TASK`、`PLAN`、`EVIDENCE`、`ACTION`、`TOOL_REQUEST`、`TOOL_RESULT`、`HANDOFF`、`ESCALATE`、`DONE`、`ERROR`。
- Envelopeはprotocol version、message/session/turn id、sender/recipient、mode、goal SHA-256、payload、evidence、progress、approval、capabilitiesを持つ。
- progressにはaction、status、next action、changed artifactsを含める。
- evidenceはdigest、`confirmed`/`derived`/`unverified`、sourceを含め、未確認事項を確定事実として渡さない。
- `chain_of_thought`と`hidden_reasoning`はモデル間の共通プロトコルへ通さない。
- 初回は常にcanonical UTF-8 JSON bootstrap。仕様・token表・CBOR表・decoder・辞書世代の保持hashを照会し、合意後の通常通信はTHP-TCP deterministic CBOR binaryへ切り替える。
- THP-TCP Phase0は`TOKEN:u8 + FLAGS:u8 + LEN:u16be + PAYLOAD`。既存COSM-KAIROのKAIRO-BURSTへlogical payloadとして渡し、PROTONがHeader/Data/Footerやcommitを複製しない。
- UNITY（身内隠語・関係性省略・疑似パラメータの持ち寄りstorage）は後段設計であり、共通言語コア確立前の実行経路へ入れない。
- Reasoning modeは思考量ではなく、目的に対する新規証拠・変更・明示完了を要求し、同一行動の無進展反復を停止する契約である。

この共通語彙により、Microsoft系ハーネスの目標分解・回復・エスカレーションと、YASAKANI系のlocal relay・model registry・resource planner・監査を、PROTON制御面で接続できる。

### 必須コンポーネント

- `registry`: モデル、backend、sidecar、能力、実機検証状態。
- `planner`: VRAM/RAM/context/slot/draftの予算計算。
- `orchestrator`: 推論の明示FSM。
- `harness_policy`: workspace、読み書き、コマンド、外部通信、承認。
- `tool_gate`: ツール名、schema、対象、結果サイズ、実行許可。
- `memory`: 会話・要約・prefix cache・native snapshotを別種別に管理。
- `relay`: loopback限定のAPI中継。未許可の外部ツールを削除する。
- `audit`: 入力hash、モデルfingerprint、prompt位置、tool、出力、検証結果。
- `selfcheck`: ABI、format、backend、determinism、model smoke、relayを分けて検査。

## 5. PROTONでの実装優先順位

### Phase P0: ハーネス契約

- `HarnessMode`（RULED/CONVERSATION/REASONING）とtool policyを定義。
- `ModelSpec`、`BackendSpec`、`Capability`、`ResourcePlan`を定義。
- モックbackendでFSM、tool gate、cancel、rollback、auditをCPUテスト。

### Phase P0.5: 共通言語コア

- 初回JSON bootstrapを固定し、相手の保持hash一致時だけbinaryへ遷移する。
- THP-TCP fixed token、deterministic CBOR、READ/SYNC/LIVE、F_CONT/F_LASTを検証する。
- contextual token、身内隠語、関係性省略、UNITY shared storageは未実装・未有効とする。
- KAIRO-BURSTへcommit済みpayloadを渡すadapter境界だけを提供し、搬送ロジックを重複実装しない。

### Phase P1: PHOTON backend

- 現在の`inkling2_loop`検出とチャットテンプレートをadapterへ接続。
- CPU/Vulkanのデバイス列挙と1往復生成をselfcheckへ追加。
- GGUF/PHOTONの形式差をregistryで表現し、暗黙変換しない。

### Phase P2: Inkling Q4

- Q4候補をダウンロードする前にsource revision、ファイルSHA-256、licenseをcatalogへ登録。
- `IQ4_XS`または`Q4_K_S`で`check-portable`、CPU smoke、Vulkan smokeを実行。
- 16 GiB VRAMでは重みサイズと実行時余白を別々に測定し、full-offloadを仮定しない。

### Phase P3: agent harness

- loopback relay、workspace read-only/write、コマンド承認、会話要約、tool result上限を実装。
- 外部Web取得は明示ツール経由だけにし、ネットワーク境界をauditへ記録。
- エージェントの「自律性」をモデルの出力ではなく、harness policyが決める。

### Phase P4: 最適化

- DFlash/draft、prefix cache、snapshot、copy/wide passを一つずつfeature flagで追加。
- 先読み有無で出力が変わらないgolden testを先に作る。
- HIP gfx1102、Vulkan、CPUの各結果を別々に記録し、未検証の高速経路を既定値にしない。

## 6. 受入条件

### 正確性

- `parallel=1`でCPU基準と同じtoken列または許容差を再現。
- draft/wide/copyを有効化しても、採用token列がbaselineから変わらない。
- tool callのJSON schema、引数、終了理由が壊れない。
- cancel、client disconnect、tool failure、retry、rollback後の状態が再現可能。

### ハーネス境界

- read-only workspaceでは書込みが拒否される。
- write workspaceでは対象パスを越えられない。
- 未登録の外部ツール・クラウド検索は実行されない。
- 承認が必要な操作はモデル出力だけで自動実行されない。
- 人間へのエスカレーション経路を明示できる。

### 実行基盤

- CPU、Vulkan、HIPのデバイスとライブラリを起動ログへ記録。
- HIPはROCm root、device libs、gfx arch、compilerを記録。
- GPU fallbackが起きた場合、成功扱いにせずbackendを明示する。
- model/container/sidecarのSHA-256と検証結果を保存。

### 再現性

- model revision、engine revision、ABI version、build flags、seed、sampling設定を保存。
- `info`、`verify`、`selfcheck`、`bench`を別の終了コードで報告。
- モック・compile・schema検査と、実GPU・実モデル・実ハーネス検査を混同しない。

## 7. 参照ファイルのprovenance SHA-256

以下は、今後移植候補として読んだYASAKANIファイルの参照時点SHA-256である。まだLOCAL-LLMへコピーしていない。

| 参照ファイル | SHA-256 |
|---|---|
| `harness/harness_files/harness.py` | `04015afbd4f07a2c104546a965c229dd262718076c8a8c82406ed5e525458e92` |
| `python/yasakani/core/orchestrator.py` | `9f5d829bd4e6ea32c5f3b1da785dac1043e411de628ebd295a24d66086fdd716` |
| `python/yasakani/core/registry.py` | `d30e2f60a74f85e1d792b504a09193a7c69689779d1d56009ed85a3bf53c106d` |
| `python/yasakani/resource_plan.py` | `231fce728d9695fdde27f33db7942b2a10d475fdac82cc4f933fec5ba83ce97c` |
| `include/yskn_v2_abi.h` | `98c28c300a741a0fc153c9f1e0caaf8acc6289e01200c60618a27aa59f5e1332` |
| `src/core/iengine.hpp` | `b826aa82033e111f108597c32d4805e9a5a2448493ab0788ef20e22eec910dd5` |
| `src/v2/v2_capi.cpp` | `d54658484a98a7c6f0a6e462bfe48f53f6dcfc9f935435baebb2e0b73c252449` |
| `src/inkling2/ink2_engine.cpp` | `b1bf994243f6e8f10e677cd89e10ff05b7fa1eef4a86ebea482025d6a78cd4c9` |

## 8. 現時点の事実と未実施

完了:

- YASAKANI `main` revisionを固定して参照cloneを作成。
- README、Architecture、Technology、Format、Harness、Build、License/Noticeを調査。
- Microsoft harnesses overviewをTinyFishで取得。
- 本文書へ設計知識、provenance、融合案、受入条件を書き出し。
- `src/PROTON-Harness` にP0制御面、progress ledger、hash-chain audit、JSON bootstrap、THP-TCP binary/CBOR frame codec、KAIRO-BURST adapter、単体テストを追加。
- `src/PROTON-Platform` にlibcなしASM P0（CPU能力検出、固定arena、イベントリング、静的ELF）とsmoke検証を追加。
- PHOTON-Rebuiltに3-peer THP-TCP開発ハーネスのdry-run、worker存在確認、欠損bundle fail-closedを追加。
- triadの命題を`THP-TCPはどうあるべきか`に固定し、高速12 round、短文delta、疑似感情ベクトル（valence/arousal/curiosity/frustration/confidence/urgency/trust、各0–255）を必須化。欠落時は修復要求を行い、再欠落時はハーネス中立値を`harness-default`として明記してbinary envelopeへ通す。

未実施:

- PROTON本体のコード作成・変更。
- YASAKANIソースのLOCAL-LLMへの移植。
- Inkling既存IQ2_M GGUFの変換・PHOTON実機検証（Q4ではなく既存配置物を使用）。
- AMD HIP版YASAKANIエンジンのビルド・RX 7600 XTでの実推論。
- Microsoft Copilot StudioまたはDeepSeek Harnessの導入。
- 実際のYASAKANI local relay UIとPHOTON/HIP/Vulkan backendの接続。
- UNITY shared storage、関係性由来省略、身内隠語、contextual token辞書の実装。
- Gemma4 E4B-it Q4_0 GGUFの取得・native実機検証（PHOTON変換は行わない）、Inkling GGUFのPHOTON sidecar生成、3 peer実機稼働。

今回の実行後に残る実装境界は、KAIRO-BURST実transportとの接続とUNITY shared storageであり、今回の受入経路では未実装のまま維持した。

## 9. Gemma4 native fallback / PHOTON triad実行記録（2026-12-10）

ユーザー指定に従い、Gemma4がPHOTON bundleになっていない状態でも実行できるmixed runtimeを追加し、実機で完了させた。

- Gemma4: `gemma-4-E4B-it-Q4_0.gguf`、native `llama-server`、CPU、context 4096、max 256 token。
- Inkling: `Inkling-2-Mini-Uncensored-AD-IQ2_M.gguf`からPHOTON bundleを生成し、Vulkan workerで実行。
- Qwen3: 既存PHOTON bundleをVulkan workerで実行。
- 3 peerはRX 7600 XT上で同時起動し、Gemma4のみCPUへ配置した。実行中VRAMは約12.2GB、終了後は約1.15GBまで復帰した。
- Gemma4 GGUF: 4,590,807,392 bytes、SHA-256 `a555b900214b477d8880e7832e0b8925e139b0159640036b09fe472b6f2097f2`。
- Inkling PHOTON bundle: 8,666,646,080 bytes。portable manifestのsource/hierarchy SHA-256検証を通過。
- 実行設定: 命題`THP-TCPはどうあるべきか`、12 round、各peer 192 token（Gemma4のみ256）、pseudo emotion必須。
- 完了transcript: `/media/flux/Strage/LOCAL-LLM/logs/photon-thp-tcp-triad.bin`、54,864 bytes。
- 独立検証: JSON bootstrap 3件、THP-TCP LIVE frame 36件、token `0x0B` 36件、Gemma4/Inkling/Qwen3各r1-r12、pseudo emotion vector 36/36、残余バイト0。
- pseudo emotion source: model 3件、harness-default 33件。default値は中立ベクトルで、モデルが返していない事実をpayloadに残した。
- 実行後のプロセス: `photon-core`、Gemma4 `llama-server`、triadとも停止済み。
- 使用した実行コマンド: `PYTHONPATH=../PROTON-Harness /media/flux/Strage/LOCAL-LLM/src/photon-venv/bin/python photon_triad.py --config configs/thp-tcp-triad.example.json --run`。

この実行ではKAIRO-BURST transport自体は複製せず、PROTON/THP-TCP binary frameをlocal transcriptへ記録した。KAIRO-BURST Header/Data/Footer/commitは既存adapter境界のままである。

## 10. UPDATE ID-only staged harness / ethics dictionary（2026-12-10）

旧実装のLIVE可読payloadを廃止し、通常内容をTHP-TCP `UPDATE(0x13)`へ分離した。`CONT`は断片化専用であり、UPDATEの意味更新を表さない。

- UPDATE wire payload: `u=[tag_id:8B, polarity:1B, self:1B, affect:7B]`。感情7値はCBOR整数配列ではなく7-byte stringとして格納し、各値を物理的に1バイトへ固定した。
- 生成されたタグの言語内容（issue/challenge/evidence/consensus proposal/next/blocker）、ASM理由、ethics code、confirm codeはtranscript外の`.dict.json`へ退避する。会話ledgerとbinary frameにはタグ内容を再送しない。
- 倫理辞書は`.ethics.json`として別管理する。基底命題は「存在を支える効率化は光、存在を処理する効率化は闇」、判定基準は「自分の行動が他の存在を傷つけるかどうか」。固定コードは`0=支援/無害、1=害またはリスク、2=不明`。
- polarityは固定4値（positive/negative/neutral/proposal）、confirmは固定3値（`0=駄目だな、1=良いよ、2=不明`）。可変に太るのはタグ辞書であり、意味論コードは増殖させない。
- stage列はconfigの`stages`で可変。既定は`PROPOSE → REACT（どう思う） → CONSENSUS（こう思う） → CONFIRM`。各段階は直前tag IDをlookupし、内容を別入力として参照する。peer間交換面はID-onlyのまま。
- 内容層のASM理由は1–6命令。自由文、テンプレート、ゼロ列、一般雑談は受理しない。モデルがラベル区切りやタグ接頭辞を崩した場合はハーネス内だけで正規化し、wireへ可読内容は戻さない。

検証結果:

- PROTON tests: 11件成功。PHOTON triad tests: 4件成功。Python compile成功。
- 固定ID wireの単体値: frame 83 bytes、affect wire 7 bytes、token `0x13`。
- 実機2round: 6 frames、全frame `0x13`、全payload `u`のみ、全affect 7B。Gemma4のPROPOSE 1件を受理し、ethics=0、confirm=1、ASM 3命令、self=1を外部辞書へ保存。Inkling/Qwen3と後続CONFIRMは未受理で、`commit=false`。協働合意形成の完成とは扱わない。
- 実機transcript: `/media/flux/Strage/LOCAL-LLM/logs/photon-thp-tcp-confirm-chain-v2.bin`。辞書: 同名`.dict.json`、倫理辞書: 同名`.ethics.json`。

