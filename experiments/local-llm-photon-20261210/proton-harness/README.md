# PROTON Unified Harness P0

PROTONの最上位制御面です。モデルを動かすだけのランナーではなく、
「何を実行してよいか」「どのworkspaceへ触れるか」「いつ承認を要求するか」
「失敗時に回復・エスカレーションするか」を決めます。

## 融合したもの

- Microsoftのハーネス概念: `RULED`、`CONVERSATION`、`REASONING` の実行契約。
- YASAKANIの実装知見: local relay前提、ModelRegistry、資源計画、workspace境界、
  tool gate、状態管理、監査、バックエンド交換可能性。

PageIndex2GPTは別プロジェクトであり、このハーネスには依存させません。

## P0で固定した契約

- モードとpolicyが一致しない要求を拒否。
- 未登録toolは拒否。
- 書込みtoolは承認なしに実行不可。
- 外部networkは既定で拒否。
- workspace外の絶対パス・`..`・symlink経由の脱出を拒否。
- セッション遷移を明示FSMで管理。
- 目的に対する新規証拠・ファイル変更・明示完了を各ステップで記録し、同一作業の無限反復を停止。
- 無進展を検出したら、成功扱いせず`RECOVERING`へ移し、再計画またはエスカレーションを要求。
- prompt本文を既定監査ログへ保存せず、goal hashと制御イベントをhash-chainで保存。
- backendは`ModelSpec.backend`で参照し、PHOTON/Vulkan/HIP/ASMを交換可能にする。

## LLM間共通言語コア

初回は必ずJSON bootstrapを使う。仕様・固定token表・CBOR field表・decoder・相手の
保持hashを照合し、合意成立後だけTHP-TCPのdeterministic binary semantic deltaへ切り替える。
JSONは通常通信に使わない。contextual tokenと辞書由来の省略は、共通言語コアが安定した
後段のUNITYで追加する。

KAIRO-BURSTのHeader/Data/FooterとcommitはCOSM-KAIROが所有する。PROTONは
`kairo_burst.py`のadapter境界からlogical payloadを渡すだけで、搬送を複製しない。

## 実行

```sh
PYTHONPATH=. python3 -m unittest discover -s tests -p 'test_*.py'
```

ASM P0はこの制御面の下位backend substrateです。次段で、
`ModelSpec`のresource/capability宣言、loopback relay、PHOTONのhealth/streaming、
そしてASMイベントリングへの実行telemetry接続を追加します。

