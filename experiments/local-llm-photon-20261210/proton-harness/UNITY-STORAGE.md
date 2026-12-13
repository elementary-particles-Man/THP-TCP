# UNITY shared storage（後段設計・未実装）

UNITYは、共通言語コアが確立した後に導入する。各peerが保持する仕様・辞書・decoder・
関係性省略・疑似パラメータをhashとdeltaで持ち寄る共有状態層である。

```text
初回JSON bootstrap
  -> 最新参照・hash・相手の保持hash
  -> 一致: LIVE / 旧版: SYNC delta / 未知: READ参照
  -> dictionary ACK
  -> contextual token activation
```

毎セッションに仕様・辞書本体を再送しない。共有ストレージ、mirror、または
content-addressed cacheを参照し、sessionではmanifest hashと必要なdeltaだけを交換する。

将来のentryは `base`、`shorthand`、`relationship`、`pseudo_parameter` に分類し、
`meaning_hash`、`scope`、`owner`、`revision`、`relationship_hash`、失効条件、peer ACKを
持つ。受理前の隠語・省略はbinary tokenに昇格させない。

これは現在のPROTON共通言語コアの実行経路ではない。仕様を先に安定させてから実装する。
