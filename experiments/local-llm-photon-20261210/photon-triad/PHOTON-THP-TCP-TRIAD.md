# PHOTON THP-TCP triad

`photon_triad.py`は、PHOTON workerとネイティブGGUF APIを混成した3つのpeerを起動し、
命題「THP-TCPはどうあるべきか」を高速反復でレビューさせるハーネスです。

段階列はconfigの`stages`で可変です。既定例は
`PROPOSE → REACT(どう思う) → CONSENSUS(こう思う) → COMMIT`です。
各段階は直前IDを外部辞書lookupして反応し、段階名・順序・指示文を固定しません。

現在の処理は次のとおりです。

1. 初回は各peerのJSON bootstrapをtranscriptへ記録する。
2. workerの生成結果をPROTON semantic envelopeへ入れる。
3. `LIVE_ACCEPTED`を明示して、通常の内容更新をTHP-TCP `UPDATE(0x13)`へ変換する。
   `CONT`は断片化だけを担当し、UPDATEの意味を持たない。
4. UPDATEは数値キーのdeterministic CBOR envelopeとし、会話側の本文は固定4スロット
   `u=[tag_id(8B),polarity(1B),self_init(1B),affect[7B]]`だけを持つ。タグの6内容
   `issue/challenge/evidence/consensus_proposal/next/blocker`は外部のtag dictionaryへ保存する。
   倫理辞書は別の固定層として、`0=無害/支援、1=害またはリスク、2=不明`を定義する。
   基底命題は「存在を支える効率化は光、存在を処理する効率化は闇」、判定基準は
   「自分の行動が他の存在を傷つけるかどうか」とする。
5. peer ledgerにはタグ内容を入れず、`UPDATE|tag_id|polarity|self|affect`だけを渡す。同じ内容は同じ
   IDへ収束し、辞書側で解決する。辞書は太ってよいが、意味論コードは固定4値のままにする。
   モデルにもL1固定配列→L2外部辞書/ID→L3差分/参照/圧縮の
   順で最小ビット化を自発的に探させる。
6. モデル出力は人間向けラベルや自由文を許さず、内容登録用の
   `UPDATE|issue|challenge|evidence|consensus_proposal|next|blocker|polarity|ethics|confirm|ASM|self|affect[7]`
   の一行だけを生成する。
   これは会話フレームへは渡さず、ハーネスがID化して辞書へ退避する。欠落時は再生成し、
   線上には原文・役割・試行理由・監視情報を出さない。
7. 全roundのbinary transcriptを保存する。

`runtime: photon`のpeerは`source` GGUFを持ち、不足している場合はPHOTONのnative
compatibility check、sidecar探索／校正、bundle生成、SHA-256検証を経てから起動対象に
なります。`runtime: native`のpeerはPHOTON変換を要求せず、指定したllama-serverの
localhost OpenAI互換APIで同じPROTON/THP-TCP境界へ参加します。

Gemma4は現在、RX 7600 XTのVRAMをInkling/Qwen3と競合させないため、Q4_0 GGUFを
CPUネイティブで起動します。これはPHOTON化の代替実行経路であり、疑似感情ベクトルと
JSON bootstrap、binary UPDATEの契約は共通です。

KAIRO-BURSTのHeader/Data/Footer、retry、checksum、4KB commitはこのscriptに複製せず、
COSM-KAIRO adapterの責務として残します。

## Dry-run

```sh
python3 photon_triad.py \
  --config configs/thp-tcp-triad.example.json
```

dry-runはLLMを起動せず、PHOTON bundleまたはnative source/serverの存在を確認します。
既定設定は12 round、Inkling/Qwen3は最大192 token、Gemma4は最大256 tokenです。

## PHOTON conversion

```sh
python3 photon_triad.py \
  --config configs/thp-tcp-triad.example.json \
  --prepare
```

`--prepare`は3モデルすべてのsourceと実行系を事前確認し、欠損がある場合は
PHOTON変換を開始せず、fail-closedで終了します。native peerのsourceはそのまま検証し、
PHOTON bundleを作りません。

## 実行

```sh
python3 photon_triad.py \
  --config configs/thp-tcp-triad.example.json \
  --run
```

`--run`は必要なPHOTON conversionを完了し、native peerのserverを検証してから3つの
peerを起動します。今回の実行構成はGemma4 native、Inkling PHOTON、Qwen3 PHOTONです。
現在の実装はKAIRO-BURSTの実transportを複製せず、PROTON `UPDATE(0x13)` frameを
ローカルのtranscriptへ記録します。JSON bootstrapだけが可読な初回制御面で、以後の
通常内容面は数値キー・固定配列・タグIDです。タグ内容はtranscriptと別の
`.dict.json`へ保存されます。

これはPHOTON Rebuiltの非商用・無償利用条件、各モデルのライセンス、llama.cppの
ライセンスを置き換えません。
