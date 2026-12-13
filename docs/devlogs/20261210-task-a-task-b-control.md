# THP-TCP研究 統括管理記録: TASK-A / TASK-B 分離

管理ID: `THP-TCP-ADMIN-SEPARATION-20261210`

基準commit: `d07b6334eddc38c1fbad31ed345cc4faf52f2de9`

この記録は、ローカルLLM実験環境の安定稼働と、THP-TCPの言語・意味研究を同じ成功条件で扱わないための管理境界である。PHOTONは有限資源を活用する実行手段であり、研究の最上位目的ではない。

## 共通方針

- TASK-AとTASK-Bは、進捗、障害、測定結果、受入条件、未完了事項を個別に記録する。
- TASK-Aの性能作業は、TASK-Bの研究を無期限に遅延させない。
- TASK-Bの会話不成立は、TASK-A環境を根拠なく再構築する理由にしない。
- 両者の変更は、実測された依存関係がある場合だけ行う。
- THP-TCPの段階的な機能成立は判定するが、言語全体の恒久的完成は宣言しない。

## TASK-A: ローカルLLM三体の安定稼働

### 目的

THP-TCP実験が再現可能な状態で、三体のローカルLLMを同時・継続稼働させる。判定対象はruntime healthと資源利用であり、意味理解や合意形成ではない。

### 現在状態

`PARTIAL / 再現手順は存在、常駐稼働は未確立`

既存の実機証拠では、Qwen3-4B PHOTON worker 3体がAMD Vulkan上で起動し、3ラウンド・9 turnの輸送処理まで完了している。ただし、現在はプロセス停止状態であり、安定常駐・再起動・監視の受入までは完了していない。

証拠:

- 実行結果: `experiments/local-llm-photon-20261210/verification/photon-thp-tcp-pixel-hypothesis-run-20261210.json`
- 保存transcript: `logs/experiments/photon-thp-tcp-pixel-hypothesis-20261210.bin`
- worker構成: 3 x Qwen3-4B PHOTON / AMD Vulkan

### 受入条件

1. 固定configから三体を同時起動できる。
2. 各workerのready、PID、GPU backend、VRAM/RAM、CPU、context、エラーを個別に取得できる。
3. 各peerへ独立したrequestを送り、対応するresponseを取り違えず取得できる。
4. 1 peer停止・再起動・全体停止を、他peerの状態と区別して記録できる。
5. 同一条件で最低2回再実行し、起動失敗・OOM・segfault・timeoutを分類できる。
6. この受入判定に、UPDATE受理、意味理解、合意形成を含めない。

### 非目標

- PHOTON-Rebuiltやllama.cppの再開発・全面最適化
- モデルの知能、推論品質、THP-TCP合意形成の判定
- global config、driver、system packageの変更
- `LOCAL-LLM/src`の復元

### 未完了事項

- 三体の再起動・継続稼働監視
- resource telemetryの保存形式
- worker単位の障害復旧手順
- 同一configでの2回以上の安定性測定

## TASK-B: THP-TCPによるAI汎用言語研究

### 目的

三体がTHP-TCPを用いて情報・意味・辞書・差分・Envelopeを交換し、UPDATEの受理／不受理理由を観測しながら仕様を発展させる。PHOTONは意味生成・推論、Harnessは形式化・圧縮・復元を担当する。

### 現在状態

`TRANSPORT_ESTABLISHED / SEMANTIC_ACCEPTANCE_BLOCKED`

通信bootstrap、binary frame生成、辞書ID、UPDATE/CONT境界、保存transcriptは成立している。一方、Qwen3-4B PHOTON三体の直近9 turnでは自発的UPDATE受理が`0/9`で、会話・合意形成は未成立である。これはTASK-Aの失敗ではなく、TASK-Bのモデル境界／意味受理条件の未解決として扱う。

### 受入条件

1. 初回JSON bootstrap後に、仕様・token table・CBOR table・辞書世代hashを相互確認できる。
2. READ/SYNC/LIVEを区別し、共有状態がある場合は既知contextを再送せずdeltaを送れる。
3. Tagger/PIGの正規化辞書を、意味ID・世代・解像度・復元hash付きで接続できる。
4. Harnessがモデル出力をdeterministic CBOR／binary Envelopeへ変換し、受信側で復元hashを検証できる。
5. UPDATEの受理、不受理、辞書miss、再取得、確認不明を別状態で記録できる。
6. `CONT`を輸送断片化、`UPDATE`を意味更新として混同しない。
7. 受理された意味追加・修正・継承が、次turnの辞書／stateへ再利用される。
8. codecはraw、zstd、QOI、WebP、JPEG XL等をhashと実サイズで選択し、完全復元できないcodecは受理しない。

### 現在の証拠

- UPDATE受理: `0/9`
- 輸送状態: `transport-only`
- pseudo emotion: model出力`0/9`、Harness fallback`9/9`
- 圧縮評価: `docs/eval/THP-TCP-Pixel-Lossless-Compression-Hypothesis-20261210.md`
- 圧縮結果: `experiments/local-llm-photon-20261210/verification/pixel-lossless-compression-20261210.json`

### 未完了事項

- Qwen3のテンプレート出力を受理しないまま、意味核だけを安定抽出するmodel-boundary設計
- Tagger/PIG正式辞書のrevision確定と接続
- 正式辞書による辞書snapshot／deltaの再測定
- 全Envelope（header、codec metadata、hash、payload、復元）の実測
- 三体が互いのID参照だけで反証・提案・確認を継続する実験

### 非目標

- THP-TCPの恒久完成宣言
- PHOTON自体の最上位研究化
- UPDATE受理数だけを増やすための検証緩和
- model出力でないHarness補完値を、LLMの意味・感情・倫理判断として扱うこと

## 次の作業境界

次にTASK-Aを再開する場合は、固定済みPHOTON三体configでruntime healthと資源telemetryだけを測定する。TASK-Bを進める場合は、既存の輸送層を再開発せず、まずモデル境界の意味核抽出、Tagger/PIG辞書接続、Envelope復元検証を進める。どちらの作業でも、もう一方の受入条件を暗黙に代用しない。
