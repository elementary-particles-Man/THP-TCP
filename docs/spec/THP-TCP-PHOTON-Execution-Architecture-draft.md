# THP-TCP / PHOTON 実行アーキテクチャ草案

状態: 実験草案。既存のTHP-TCP Phase0仕様を変更しない。

## 目的

PHOTONのモデル実行表現とTHP-TCPの意味通信を分離し、PHOTON変換の成否にかかわらず、同じPROTON Harness・bootstrap・辞書受理・UPDATE/CONT境界で複数peerを比較する。

## 境界

```text
GGUF / PHOTON bundle
        |
        v
Source-Bundle Adapter -- hash / compatibility / worker selection
        |
        v
Worker Adapter -------- native or PHOTON request/response
        |
        v
PROTON Harness -------- stage / retry / acceptance / ethics / confirm
        |
        v
THP-TCP ---------------- HELLO / READ / SYNC / LIVE / DICT / UPDATE / CONT
        |
        v
KAIRO / UNITY --------- commit / checksum / storage / re-acquisition
```

## 原則

- JSONは初回bootstrap・交渉・修復入口に限定する。
- 通常のLIVE内容は、共有辞書のhashが一致した場合だけbinary化する。
- `UPDATE` は意味状態の変更、`CONT` は輸送分割として分離する。
- タグの本文は外部辞書へ出し、線上にはID・差分・固定幅の状態だけを置く。
- 辞書missは推測で埋めず、READ/SYNCまたは再取得要求へ遷移する。
- PHOTONの実行形式はTHP-TCPの意味論を定義しない。
- emotion、ethics、confirmationは固定フィールドとして記録できるが、軸の意味はprofile/dictionaryで管理する。
- `commit` はモデルが賛成したことではなく、プロトコル上の受理条件を満たしたことを意味する。

## 実験wire profile

PHOTON triadで使用した実験profileは次の通り。これは正式なPhase0 token tableへの追加ではない。

`UPDATE(0x13): u=[tag_id:8B, polarity:1B, self:1B, affect:7B]`

profileを正式化する場合は、token、dict hash、profile hash、CBOR field table、miss/re-request、後方互換性を別addendumとして固定し、実験ログを根拠にする。

## 失敗時の状態

- source/bundle不在: `PREPARE_FAILED`
- worker起動失敗: `WORKER_FAILED`
- bootstrap不一致: `READ_REQUIRED` または `SYNC_REQUIRED`
- dictionary miss: `DICT_RESEND_REQUIRED`
- parser/field不正: `PROTOCOL_ERROR`
- stage未受理: `PROPOSAL_REJECTED`
- 全stage受理・hash一致・checksum一致・再取得照合済み: `COMMIT_ELIGIBLE`

モデルの自由文や疑似感情だけを理由に `COMMIT_ELIGIBLE` へ遷移してはならない。
