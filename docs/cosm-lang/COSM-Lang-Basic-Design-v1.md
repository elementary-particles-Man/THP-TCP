# COSM-Lang 基本設計書 v1

Status: `REORGANIZATION BASELINE / NO-NEW-FEATURE`

## 1. 目的

COSM-Langは、AI同士が既知の意味を再送せず、状態・辞書・差分・検証結果を低負荷で共有するための体系である。人間向け表現、推論、モデル実行、記憶保管を一つのプロトコルへ混ぜない。

## 2. 構造

```text
User / external system
        |
        v
COSM-PH / User Bridge / Relay        [外部境界・作業管理]
        |
        v
J0 generic JSON -> C0 crypto -> COSM-LangP admission
        |
        +--> READ / SYNC / LIVE
        |       |
        |       +--> semantic dictionary / ID / delta
        |       +--> deterministic CBOR / Phase0 frame
        |       +--> AES-GCM / fragment
        |
        +--> PIG / Tagger references  [辞書・原本・派生表現]
        |
        +--> PHOTON / native worker  [推論実行]
```

この図は相互接続関係を示す。所属関係は別表で管理し、COSM-PHやPIGを本リポジトリへ移管しない。

## 3. COSM-LangPの確定事項

- AI-to-AIの意味交換層であり、TCP/QUICの代替ではない。
- Phase0は `[TOKEN:u8][FLAGS:u8][LEN:u16be][PAYLOAD:LEN]`。
- 固定Tokenはappend-only。contextual TokenはDICT_ACK受理後だけ使用する。
- CBORはdeterministic/canonical。CONTは輸送fragment、UPDATEは意味更新。
- AES-256-GCM、X25519、HKDF-SHA256、nonce/tag、replay境界を既存仕様のまま維持する。
- READ/SYNC/LIVEは説明文ではなく入場状態である。
- 初回の未知peerには、Phase0前のgeneric JSON能力確認を置く提案を保持する。実orchestratorは未実装。

## 4. 意味と辞書

compact dictionaryはID列だけを持ち、完全な意味定義は別の正本へ置く。`semantic_dict_hash`、`semantic_definition_hash`、`protocol_spec_hash`、`pack_hash`、generationを混同しない。

PIGは原本・BitOrder・valid bit長・派生pack・検索indexを扱う。TaggerはCOSM-OS側で確定属性・候補・未知・矛盾を識別する。COSM-LangPはこれらのhash、ID、受理状態、repair境界を交換するだけである。

## 5. 実行基盤との分離

PHOTONは推論実行の標準候補だが、COSM-LangPの意味論を所有しない。native worker、PHOTON worker、別Harnessは同じadapter境界で比較できるべきである。推論成功は意味受理を意味せず、runtime healthとprotocol acceptanceを別判定する。

## 6. 進化方針

既存文書は凍結参照し、新しい判断は新revision・新Addendum・新辞書generationへ追加する。Token・ID・意味を再定義しない。未実装を実装済みと記載しない。COSM-Langは継続発展するため、最終完成宣言を設けない。
