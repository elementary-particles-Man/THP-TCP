# THP-TCP × PIG AI効率プロファイル v2

Status: `PROPOSED / HASH-BOUND / WIRE-COMPATIBLE`

この文書は、v1プロファイルのID中心・小差分優先方針を継承し、意味定義と機械辞書の結合を正式化する。既存の固定token、Phase0 frame、deterministic CBOR、暗号、fragment、READ/SYNC/LIVEのwire契約は変更しない。

## 1. 正本とhashグラフ

意味の正本は次の循環しない有向グラフで固定する。

```text
semantic-definitions-v1.json
  --semantic_definition_hash--> semantic-dictionary-v2.json
  --semantic_definition_hash--> efficiency-profile-v2.md

semantic-definitions-v1.json
semantic-dictionary-v2.json
efficiency-profile-v2.md
preflight-json-v1.md
既存THP-TCP仕様table
  --file hashes--> manifest-v2.json
  --SHA-256--> protocol_spec_hash
```

`manifest-v2.json`自身のhashはmanifest内に書かない。従って、
`protocol_spec_hash`を意味辞書へ戻す循環は存在しない。

機械JSONのhash入力はファイルの正確なUTF-8 bytesである。BOM除去、
Unicode正規化、空白再挿入、別のJSON serializerによる再出力を行わない。
manifestに登録された入力のbyte、path、hashのいずれかが変われば受理を
拒否し、旧世代のhashへ黙って戻さない。

固定された識別子は次のとおりである。

| 識別子 | 正本 | 結合方法 |
|---|---|---|
| `semantic_definition_hash` | 完全なID意味定義JSON | 正確なUTF-8 bytesのSHA-256 |
| `semantic_dict_hash` | ID列だけのcompact辞書JSON | 正確なUTF-8 bytesのSHA-256 |
| `protocol_spec_hash` | manifest-v2 JSON | 正確なUTF-8 bytesのSHA-256 |
| `pack_hash` | THP-DICT-PACK encoded payload | headerを除くpayloadのSHA-256 |
| `dictionary_generation` | 意味辞書の発行世代 | 単調増加。旧ID再利用禁止 |

現在の固定値:

```text
semantic_definition_hash = efde5c418b97fe5a255c9ed1cd8cf33c3b57ac966d2e6abb6bb7221a24f403b2
semantic_dict_hash       = 6a73bad93320a2d6975504fd8ed3e9cf53f6dc9b7cf2ecd3d77a94763ecde3b8
preflight_spec_hash      = d09168982cfe9134c7615069a8b8d857c955ea50c3a8752815a80ac06d688d3b
```

`protocol_spec_hash`はmanifest-v2の最終bytesから計算し、ここへ埋め戻さない。

## 2. IDと意味の完全結合

`thp-tcp-semantic-dictionary-v2.json`は、表名とlocal ID列だけを持つ。各IDの意味、英語code、日本語名、適用条件は`thp-tcp-semantic-definitions-v1.json`に完全定義される。

受理条件は次の全てである。

1. dictionaryの`d`が`semantic_definition_hash`と一致する。
2. dictionaryの`voc`の表名・ID列がdefinitionsの同一表と完全一致する。
3. `g`が期待世代であり、旧世代のIDを再利用していない。
4. definitionsに存在しない表・ID、definitionsと異なる意味、暗黙の表間変換を拒否する。

definitionsは現在、表ごとにID順のflat tableであり、definition間の`ref`
を持たない。このためv1の意味グラフに循環は存在しない。将来`ref`を
追加する場合は、同一namespaceの一意な`(table,id)`、重複しない意味code、
循環のないDAGを構築時と読込時の両方で検証し、循環・重複・未解決refを
拒否する。

したがって、IDだけを盗用しても定義正本hashが一致しない限り意味受理にならない。意味名や説明文はLIVEへ再送しない。

## 3. AI間の初回経路

相手がTHP-TCPを知らない段階では、いきなりPhase0 tokenを送らない。

```text
J0: generic minified JSON capability probe
 -> C0: crypto suite selection + mutual X25519 key exchange
 -> T0: existing HELLO / HELLO_ACK
 -> D0: existing DICT_SNAPSHOT / DICT_ACK
 -> L0: existing READ / SYNC / LIVE
```

J0/C0の詳細は`THP-TCP-Preflight-JSON-v1.md`に定義する。J0は能力だけを交換し、秘密鍵、session key、辞書本文、モデルpromptを載せない。C0成功前はTHP-TCP tokenを発行しない。

## 4. AI効率の既定

AI間の既知意味の再送を最小化する。LIVEの既定は次の構造である。

```text
local-id + value/delta + sequence + deterministic CBOR
```

小規模差分にZstd、QOI、Pixel、画像codecを強制しない。PIGのZstdは、大規模snapshotの保管・再取得で、header・辞書・indexを含む実総量がrawより小さい場合だけ候補にする。codec payloadだけの縮小率をLIVE効率とみなさない。

意味定義、理由文、倫理説明、モデル固有tokenizer IDはLIVEへ出さない。必要な解像度はREAD/SYNCで辞書正本から取得する。

## 5. THP-DICT-PACK-v1

packは既存`DICT_SNAPSHOT.dict_chunk`の再構成後に処理する内側表現であり、外側schemaを変更しない。現在実装するprofileは次の一つだけである。

| profile | 内容 | 状態 |
|---:|---|---|
| 0 | raw/id-delta payload、Zstdなし | PIG共通Rustcodec実装済み |
| 1 | PIG CompressionStore/zstd artifact | encoder/decoder未実装 |

pack headerはinteger-key deterministic CBOR mapで、`semantic_dict_hash`、`protocol_spec_hash`、generation、entry count、BitOrder、有効bit長、raw byte長、profile、pack hash、representation generationを保持する。profile 0のpayloadは完全復元され、SHA-256と意味hashを検証する。

検証順序は、outer frame再構成、header境界、payload hash、profile decoder、semantic dictionary hash、semantic definition hash、protocol manifest hash、ID構造の順とする。

## 6. PIG／THP共通実装境界

PIGの`pageindex2gpt-core`が提供する純Rust `thp_dict_pack` moduleを共通codec正本とする。THP-TCPはPIG commit `fdaa073947584d38d7c50b887b6fccb1252facf8`へgit revision固定し、packの再実装を持たない。

PIGの`BitBuffer`、`BitOrder`、`SourceIdentity`、`CompressionStore`、`FmIndex`は、raw packのidentity・大規模保管・検索検証へ利用する。stable C ABI、SIMD、HIP、Vulkan、GPGPU接続は別未成立事項であり、このhash契約を変更しない。

## 7. 既存wire境界

- Phase0 frame `[TOKEN:u8][FLAGS:u8][LEN:u16be][PAYLOAD:LEN]`を維持する。
- `HELLO / HELLO_ACK / DICT_SNAPSHOT / DICT_ACK`を維持する。
- `DICT_ACK.dict_hash`は`semantic_dict_hash`を指し、`pack_hash`で代用しない。
- CONTは輸送fragment、UPDATEは意味更新であり、混同しない。
- 未知ID、世代不一致、定義hash不一致は既存READ/SYNC/ERROR/repair境界で拒否する。新しい`DICT_REQUEST` tokenは追加しない。

## 8. 状態

| 項目 | 状態 |
|---|---|
| 意味定義正本とID列のhash結合 | 本文書v2で確定案 |
| Manifestへのprofile/definition/dictionary登録 | manifest-v2で実施 |
| 初回JSON→crypto→THP順序 | 外側境界として文書化 |
| profile 0共通Rustcodec | PIG側実装・単体試験済み |
| THPからPIG codecを利用 | commit `fdaa073947584d38d7c50b887b6fccb1252facf8`へ固定して実装・試験済み |
| DICT_SNAPSHOT／DICT_ACK実接続 | 次工程 |
| READ／SYNC／LIVE実接続 | 次工程 |
| profile 1 PIG artifact pack | 未実装 |
| SIMD／GPGPU | 未成立 |
| 実PHOTON Ghost間自律通信 | 未成立 |
