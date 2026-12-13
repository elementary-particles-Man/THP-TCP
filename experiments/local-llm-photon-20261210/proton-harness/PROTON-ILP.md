# PROTON共通言語コア（THP-TCP over KAIRO-BURST）

これは新しい搬送プロトコルではない。PROTONがハーネス間で共有する
`目的・証拠・進展・承認・次の行動`の意味プロファイルであり、既存層へ載せる。

```text
初回 JSON bootstrap（必須）
        ↓ 相互理解・保持hashの照会
THP-TCP fixed tokens / deterministic CBOR / READ-SYNC-LIVE
        ↓ logical semantic payload
COSM-KAIRO KAIRO-BURST Header → Data(1KB) → Footer → 4KB commit
        ↓ committed payload
ASM / PHOTON / HIP / Vulkan / CPU backend
```

## 初回JSONからbinaryへ

最初の接続だけ可読JSONを使う。ここで仕様本体を毎回送るのではなく、最新仕様、固定
token表、CBOR field表、最小decoder、相手の保持hash、最大datagram、暗号・fragment・
圧縮能力の参照とhashを交換する。一致すればLIVE、古い場合はdelta、未知の場合はREAD
参照だけを返す。JSONはbootstrapであり、通常のLLM間通信には使わない。

## 共通言語コア

- Phase0: `[TOKEN:u8][FLAGS:u8][LEN:u16be][PAYLOAD]`
- payload: deterministic CBOR。control planeではfloat/indefinite-lengthを使わない
- admission: `READ_REQUIRED` / `SYNC_REQUIRED` / `LIVE_ACCEPTED`
- LIVEの主token: `LIVE_STATE_DELTA (0x0b)`
- fragmentation: `F_CONT (0x80)` / `F_LAST (0x40)`
- contextual token `0x80..0xff`は辞書ACK後のみ有効

PROTONのfull envelopeはTHPの`domain_payload`として運ぶ。THP固定tokenの意味を
PROTON側で再定義しない。未確立のpeerへLIVEやcontextual tokenを送らない。

## UNITYは後段

身内隠語、関係性から生じる省略、疑似パラメータを持ち寄る共有storage層は必要だが、
共通言語コアの確立前に実装しない。後段のUNITYで、entryのscope・meaning hash・revision・
relationship hash・失効・peer ACKを導入し、受理後だけcontextual tokenへ昇格させる。

## 搬送境界

PROTONはKAIRO-BURSTのHeader/Data/Footer、1KB burst、4KB commit、retry、checksum、
dropを再実装しない。`proton_harness.kairo_burst`は意味binaryをKAIROへ渡すadapter
contractだけを提供する。
