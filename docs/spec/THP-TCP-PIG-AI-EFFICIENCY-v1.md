# THP-TCP × PIG AI効率プロファイル v1

Status: `PROPOSED / WIRE-COMPATIBLE / PIG-PACK-ENCODER-NOT-IMPLEMENTED`

基準THP-TCP HEAD: `e9117823eda6273bd8dd215f9809d3e8593a2350`

PIG参照実装: `/mnt/thpdoc/Develop/COSM-BRG-ECO/PageIndex2GPT`

PIG参照HEAD: `bc26463987d5035790519993c3e0aa517551d830`
（branch `codex/COSM-PIG-P0-EX-004`、確認時の実作業ツリーはclean）

この文書は、既存THP-TCPのwire・暗号・固定token・CBOR field tableを置換しない。
PIGを意味生成器にせず、原本・辞書・派生packの決定論的保管、圧縮、復元、照合に限定する。

## 1. 最上位原則

目的は一般的なbyte圧縮ではなく、AI間で既知の意味を再送しないことにある。

```text
初回JSON bootstrap
  -> hash / generation / capabilityの確立
  -> READまたはSYNCで不足状態だけ補完
  -> LIVEではlocal ID + delta + deterministic CBOR
```

LIVEの既定経路にZstd、QOI、Pixel、画像codecを挿入しない。小さい意味差分では、codecの起動・復号・分岐がbyte削減を上回り得るためである。ZstdはPIGの大きな辞書snapshot・保管artifact・再取得候補としてのみ比較する。

人間向けの意味名・説明・設計理由はこの文書とPIG原本に置く。会話wireには意味名、説明文、再説明、モデル固有tokenizer IDを出さない。

## 2. 変更しない正本境界

次は既存正本であり、本プロファイルから変更しない。

- Phase0 frame: `[TOKEN:u8][FLAGS:u8][LEN:u16be][PAYLOAD:LEN]`
- `HELLO / HELLO_ACK / DICT_SNAPSHOT / DICT_ACK`
- deterministic CBOR、integer key優先、既存required/optional policy
- `F_CONT=0x80`、`F_LAST=0x40`、`F_ENC=0x01`
- AES-256-GCM、X25519、HKDF-SHA256、nonce/tag、fragment処理
- `CONT`（輸送）と`UPDATE`（意味・辞書更新）の分離
- Contextual tokenの`DICT_ACK(accepted)`前使用禁止
- `READ / SYNC / LIVE`の入場状態と、既存`ERROR`による拒否・修復

初回JSONはHarnessのbootstrap境界であり、Phase0 frameの代替ではない。JSONで相互参照を確立した後、既存のCBOR/wireへ移行する。

## 3. 資産の所有境界

| 資産 | 所有 | wireに載るか |
|---|---|---:|
| protocol説明、状態機械、既存token/fieldの意味 | THP-TCP | 参照hashのみ |
| semantic dictionary原本 | THP-TCPの辞書資産 | 直接は載せない |
| SourceIdentity、原本SHA-256、valid bit長、BitOrder | PIG | pack metadataで必要時のみ |
| 可変bit辞書、code table、zstd frame | PIG派生表現 | 通常LIVEには載せない |
| FM-index、Bloom、range復元 | PIG派生検索表 | 載せない |
| token/CBOR/flag tableの原本 | 既存THP-TCP正本 | 辞書に複製せずmanifest hashで束ねる |
| CBOR encode/decode、fragment、暗号、受理判定 | THP-TCP/Harness | 既存契約のまま |

PIGの`pageindex2gpt-core`はRust APIであり、安定C ABI、SIMD実装、HIP/Vulkan/GPGPU接続をこのプロファイルは主張しない。GPU接続は別工程であり、PIGの辞書意味論を変更しない。

## 4. hashとgenerationの分離

同じ「世代」という語を複数の対象に使わない。

| 識別子 | 対象 | 生成規則 |
|---|---|---|
| `protocol_spec_hash` | 既存仕様・tableのmanifest | manifestの正確なUTF-8 bytesのSHA-256 |
| `semantic_dict_hash` | compact semantic dictionary原本 | JSONの正確なUTF-8 bytesのSHA-256（末尾LFを含む） |
| `dictionary_generation` | 意味辞書の発行世代 | 発行者が単調増加。旧IDを再利用しない |
| `source_generation` | PIG catalogの原本登録世代 | PIG内部の原本世代。意味世代ではない |
| `representation_generation` | PIG圧縮・FM-index等の派生表現 | PIGが派生artifactから生成。意味hashではない |
| `pack_hash` | packのencoded payload | metadataを除いたencoded payloadのSHA-256 |

`HELLO.dict_hash`と`DICT_ACK.dict_hash`は`semantic_dict_hash`を指す。`pack_hash`や`representation_generation`で代用しない。

## 5. 機械辞書の最小形

正本は次のcompact JSONである。

`docs/spec/tables/thp-tcp-semantic-dictionary-v1.json`

現在のhash:

```text
49c82c4b197238ef65a6e87c3681be111d5e97db5f7e1b876c95397283727a06
```

トップレベルのキーは次の意味を持つ。

| key | 型 | 意味 |
|---|---|---|
| `f` | text | format識別子。`THP-TCP-SD` |
| `v` | uint | dictionary format version |
| `p` | uint | semantic profile。`1`はcompact ID profile |
| `g` | uint | dictionary generation |
| `r` | bstr相当hex | protocol manifest hash |
| `voc` | map | table名からlocal ID列への対応 |

`voc`の配列は`[local_id]`だけを持つ。`stable_code`を重複して保存しない。辞書hashがID namespaceを固定し、generation更新は既存列を保持して末尾へ追加する。ID再利用、意味の再定義、表間の暗黙変換は禁止する。

現在のv1語彙は次のとおり。

| table | ID | 意味 |
|---|---:|---|
| `pol` | 1/2/3/4 | positive / negative / neutral / proposal |
| `act` | 1/2/3/4/5 | observe / challenge / propose / confirm / repair |
| `asm` | 1/2/3/4/5/6 | CMP / REF / PACK / EMIT / VERIFY / REPAIR |
| `eth` | 1/2/3/4 | no-harm / harm-risk / unknown / block |
| `aff` | 0/1/2/3/4 | neutral / positive / negative / concern / resolve |
| `cfm` | 1/2/3 | accept / reject / need-evidence |
| `rel` | 1/2/3/4/5 | supports / contradicts / refines / depends / aliases |

`aff`の値は1 byteに収める意味codeである。感情の推測を許可するものではなく、送信側が明示したときだけ意味を持つ。`eth`は「自分の行動が他の存在を傷つけるか」を評価するための語彙候補だが、既存CBOR fieldに追加するwire変更ではない。

既存のfixed token、CBOR field、Phase0 flagは`r`が指すmanifestで束ねる。辞書JSONへ複製しない。

## 6. ID中心会話の契約

1. bootstrapでは、仕様hash、table hash、`semantic_dict_hash`、generation、利用可能profileを交換する。
2. 相手がhashを受理するまで、contextual IDや語彙IDをLIVE意味として送らない。
3. 受理後のLIVEは、既知ID、値、delta sequence、必要なrepair requestだけをdeterministic CBORで送る。
4. 意味名、定義、理由文、感情説明、倫理説明は再送しない。必要ならPIG原本をREAD/SYNCで取得する。
5. 同じ意味を別IDで再登録しない。別表のIDは表名をnamespaceとする。
6. 未知ID、generation逆行、hash不一致、relation循環は受理しない。
7. 未知IDのための新token `DICT_REQUEST`は追加しない。既存の`SYNC_REQUEST`、`SYNC_DELTA`、`ERROR`、`repair_request`を使う。

## 7. THP-DICT-PACK-v1（提案）

これは`DICT_SNAPSHOT.dict_chunk`の中身として将来使用できる提案であり、現在のv1.x外側schemaを変更しない。外側の`context_id/dict_seq/dict_total/dict_chunk`でpack全体をfragmentする。欠片を個別に意味処理せず、全再構成後に検証する。

pack headerはdeterministic CBOR integer mapを想定する。

| key | 型 | 意味 |
|---:|---|---|
| 0 | uint | pack format = 1 |
| 1 | bstr 32 | `semantic_dict_hash` |
| 2 | bstr 32 | `protocol_spec_hash` |
| 3 | uint | `dictionary_generation` |
| 4 | uint | entry count。table entryの総数 |
| 5 | uint | BitOrder。0=Msb0、1=Lsb0 |
| 6 | uint | encoded前の有効bit長。u64範囲 |
| 7 | uint | encoded前のraw byte長。u64範囲 |
| 8 | uint | pack profile。0=raw/id-delta、1=PIG storage candidate |
| 9 | bstr 32 | encoded payloadの`pack_hash` |
| 10 | bstr 32 | `representation_generation`。PIG hex digestをraw bytes化 |

hash検証順序は、(1) outer frame再構成、(2) pack headerのサイズ・enum・generation検証、(3) payload hash、(4) codec復元、(5) semantic dictionary hash、(6) protocol manifest hash、(7) ID／relation構造検証とする。

profile `0`は小さなdictionaryのraw/id-delta経路で、Zstdを使わない。profile `1`はPIGの`CompressionStore`／zstd frameを保管・大規模snapshot候補として扱うが、THP-DICT-PACKのencoder/decoderは未実装である。packが小さくなることを測定できない場合、rawを選ぶ。

`DICT_ACK.status=accepted`で受理するhashはsemantic hashであり、packの圧縮率やcodecを意味受理条件にしない。

## 8. PIGとの接続点

PIG側で利用可能な既存Rust APIは次のとおり。

- `BitBuffer` / `BitOrder` / `BitRange`
- `SourceIdentity { sha256, byte_len, valid_bit_len, bit_order, source_generation }`
- `SourceStore`の原本SHA-256・catalog・generation照合
- `CompressionStore::compress` / `compress_timed`
- `CompressionStore::validate` / `restore_all` / `restore_range`
- `CompressionStore::to_json_bytes` / `from_json_bytes`
- `FmIndex::build`とidentity-bound sidecar

PIGの現行実装は、`BitOrder`と有効bit長を検証し、辞書・code table・frame hash・復元範囲を確認できる。これは本プロファイルの保管・検証に利用する。

### 8.1 今回の実辞書入力測定

対象は本プロファイルのcompact dictionary JSONそのもの。PIG CLIで一時rootへ`register -> inspect -> compress -> search`を実行した。詳細証跡は`docs/eval/THP-TCP-PIG-Dictionary-20261215.json`に保存する。

| 測定値 | 結果 |
|---|---:|
| 原本SHA-256 | `49c82c4b197238ef65a6e87c3681be111d5e97db5f7e1b876c95397283727a06` |
| 原本byte長 / valid bit長 | 236 B / 1888 bit |
| `inspect` | PASS |
| raw + zstd payload | 167 B |
| stage1 encoded | 210 B |
| stage2 total retained | 3318 B |
| 全復元 | byte-exact PASS |
| persisted FM-index | 613 B、restart direct search PASS |
| 64 bit検索 | `matches_bit_starts=[48]`、PASS |

この小さな辞書では、Zstd payload単体は236 Bから167 Bへ減るが、辞書・frame・position index・FM sidecarを含む総保持量は3318 Bになる。したがって、AI間LIVEの既定codecにZstdを採用しない判断を実測が支持する。PIGは大きなsnapshotの保管・再取得で、全envelopeを含む実サイズがrawより小さい場合だけ使う。

PIGのbit検索上限は1..=64 bitである。72 bit needleは拒否され、64 bit needleで検索を再実行してPASSした。この境界はpack受入試験へ固定する。

ただし、次は未成立である。

- THP-TCPからPIG crateを依存する共通crate接続
- `THP-DICT-PACK-v1`の実wire encoder/decoder
- PIG artifactからのpack metadata自動生成
- PHOTON/HIP/Vulkan/SIMDへの辞書codec接続
- 三体実モデルによるID受理と未知ID修復のE2E

## 9. 受入条件

### P0-1: 原本・hash

- manifestの全ファイルhashが一致する。
- semantic dictionaryの正確なbytesから`semantic_dict_hash`が再現する。
- 同一bytesを複数回登録してもPIGの原本登録が冪等である。

### P0-2: PIG可逆性

- `SourceIdentity`のSHA-256、byte長、valid bit長、BitOrderが一致する。
- `CompressionStore::validate`が成功する。
- `restore_all == original`、範囲復元、非byte整列、破損artifact拒否が成立する。
- FM-indexを使う場合、sidecarのidentity・generation・checksum不一致を拒否する。

### P0-3: THP境界

- pack bytesを既存`DICT_SNAPSHOT`へ入れてfragmentし、再構成後に同一hashへ戻る。
- `HELLO`／`DICT_ACK`の`dict_hash`はsemantic hashとして扱う。
- LIVE payloadに意味名・説明文・Zstdを入れず、ID＋deltaのdeterministic CBORだけで復元する。
- 未知ID・generation逆行・hash不一致が既存SYNC/ERROR/repair境界で拒否される。

## 10. 状態分類

| 項目 | 状態 |
|---|---|
| 既存Phase0/CBOR/AES-GCM/fragment | 実装済み・基準HEADで試験済み |
| PIG BitBuffer/SourceIdentity/CompressionStore/FmIndex | PIG側実装済み・THP未接続 |
| compact semantic dictionary原本 | 本文書で作成 |
| protocol manifest | 本文書で作成 |
| AI効率優先のraw ID-delta profile | 本文書で提案 |
| THP-DICT-PACK-v1 encoder/decoder | 未実装 |
| ZstdをLIVE既定にしない判断 | 設計決定。実wire性能は未測定 |
| PIG artifactの実辞書入力測定 | 実施済み。236 B原本、byte-exact、FM restart search PASS |
| formal Tagger/PIG共通辞書との接続 | 未確認 |

このプロファイルを正式wire仕様へ昇格するには、P0-1〜P0-3の実装試験と、既存v1.x decoderとの相互接続を別途PASSさせる必要がある。
