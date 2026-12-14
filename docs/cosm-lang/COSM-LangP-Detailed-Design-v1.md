# COSM-LangP 詳細設計書 v1

Status: `INHERITED FROM THP-TCP / WIRE-FROZEN`

## 1. 現行参照

| 領域 | 現行正本 |
|---|---|
| frame/flags | `docs/spec/THP-TCP-Phase0-Frame+Flags-v1.0.md` と対応JSON |
| bootstrap/fragment/crypto | `docs/spec/THP-TCP-v1.0.1-Addendum.md`、`v1.0.2-Addendum.md` |
| READ/SYNC/LIVE | `docs/spec/THP-TCP-v1.0.3-Addendum.md` |
| CBOR | `docs/spec/THP-TCP-CBOR-FieldTables-v1.0.md` と対応JSON |
| crypto assumptions | `docs/spec/THP-TCP-AESGCM-KeyMgmt-v1.0.md` |
| AI admission | `THP-TCP-Three-Layer-Model-v1.0.md`、`AI-Harmony-Contract-v1.0.md` |
| user boundary | `THP-TCP-User-Bridge-v1.0.md` |
| semantic efficiency | `THP-TCP-PIG-AI-EFFICIENCY-v2.md` とManifest v2 |

## 2. 入口と状態

```text
J0 JSON capability probe (提案・未実装)
  -> C0 crypto suite/key exchange (外側orchestrator未実装)
  -> HELLO / HELLO_ACK
  -> DICT_SNAPSHOT / DICT_ACK
  -> READ_REQUIRED | SYNC_REQUIRED | LIVE_ACCEPTED
```

現Rust実装はHELLO以降のCOSM-LangP境界を担当する。J0/C0は別境界として文書化され、既存Phase0 frameへ追加されていない。

## 3. Wire

固定値:

```text
TOKEN:u8 | FLAGS:u8 | LEN:u16be | PAYLOAD
F_CONT=0x80 | F_LAST=0x40 | F_ENC=0x01
FRAG_HDR = msg_id[16] | part_no[u8] | part_total[u8] | orig_token[u8]
```

固定TokenはHELLO、HELLO_ACK、DICT_SNAPSHOT、DICT_ACK、UPGRADE、ERROR、HEARTBEAT、READ_THIS、SYNC_REQUEST、SYNC_DELTA、LIVE_STATE_DELTA、PROPOSE、ACCEPT、REJECT、UPDATE。既存IDは変更しない。

## 4. Rust実装状態

`src/thp_tcp_translator/` は次を実装する。

- deterministic CBOR encode/decode
- Phase0 encode/decode、max_datagram、fragment/reassembly
- HELLO/bootstrap dictionary messages
- X25519/HKDF-SHA256/AES-256-GCM、non-fragment/per-fragment encrypted path
- LIVE_STATE_DELTA
- PIG `thp_dict_pack` profile 0の`DICT_SNAPSHOT`接続、hash/generation binding

PIG依存は `PageIndex2GPT` commit `fdaa073947584d38d7c50b887b6fccb1252facf8` に固定する。PIGのprofile 1、Tagger正式接続、GPU ABIは本実装の成立を意味しない。

## 5. 辞書・pack

`thp-tcp-semantic-dictionary-v2.json` の`voc`はlocal ID列、完全定義は`thp-tcp-semantic-definitions-v1.json`、既存wire/specと合わせた束ねはManifest v2である。pack profile 0はraw/id-deltaとpayload SHAを使い、small LIVEにZstdを強制しない。profile 1のPIG artifact packは未実装。

## 6. エラー境界

hash不一致、generation逆行、未知ID、未受理辞書、fragment欠落、CBOR不正、AEAD失敗は別状態として扱う。Harnessの補完値、疑似感情、自由文は意味受理の証拠にしない。新しい`DICT_REQUEST` tokenは追加しない。

## 7. 旧仕様との関係

`THP-TCP-Draft.md`にはMVP時点の1-byte length/no-flags記述が残る。現行ではv1.0.2 AddendumとPhase0 tableのu16be/flags/fragment規定が優先される。旧Draftは削除・改稿せず、索引上でhistorical draftとして扱う。
