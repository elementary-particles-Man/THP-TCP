# LOCAL-LLM / PHOTON / PROTON / THP-TCP 開発記録

日付: 2026-12-10

担当リポジトリ: `https://github.com/elementary-particles-Man/THP-TCP`

## 1. この記録の位置づけ

この文書は、LOCAL-LLM上で行ったPHOTON triad、PROTON Harness、THP-TCP境界の実験を、THP-TCP側の履歴として保存するための開発記録である。

PHOTON Rebuilt、llama.cpp、Goose、PageIndex2GPT等の外部リポジトリは参照物であり、本リポジトリの実装として取り込んだものではない。外部実装のライセンス、モデルウェイトのライセンス、推論結果の正しさを本記録は保証しない。

## 2. 開発の流れ

### 2.1 初期方針

目的は、PHOTONで実行可能な複数のローカルLLMを、PROTON Harnessで同じ作業列に参加させ、THP-TCPをAI間の共通言語として実験的に磨くことだった。

最初の共有面は常にJSONとした。JSONは人間が読める最小核であり、相互に既知の仕様・辞書・ハッシュを確認するためのbootstrap面である。その後は、交渉済みの辞書と意味表を参照し、通常会話をID・差分・固定長の数値へ落とす方針とした。

### 2.2 ハーネスの変化

固定的な「順番に答えさせる」だけのハーネスでは、自発的な問題提起・反論・合意確認が発生しなかった。そこで、段階を設定値にし、次のような可変列にした。

`PROPOSE -> REACT -> CONSENSUS -> CONFIRM`

段階名・順序・指示はconfigから変更できる。各turnには、問題、反論、根拠、合意形成提案、次の行動、阻害要因、極性、倫理判定、確認、ASM理由、自発フラグ、疑似感情を要求した。

重要な観測は、LLMは「相互に話し合う」という社会的概念を自動的には持たず、プロトコル上の役割・状態・受理条件を明示しない限り、独立した回答生成へ戻るということだった。したがって、会話らしさではなく、状態遷移・受理・再試行・重複排除で協働を構成する必要がある。

### 2.3 最小化したwire面

実験用の内容面は、次のUPDATE `0x13` とした。

`u = [tag_id:8B, polarity:1B, self:1B, affect:7B]`

- 初回制御面: JSON bootstrap
- 通常内容面: deterministic binary
- タグの意味内容: 外部辞書
- 会話線: タグIDのみ
- `CONT`: 断片化だけを担当
- `UPDATE`: 意味更新だけを担当
- 極性: positive / negative / neutral / proposal
- 倫理: `0=無害・支援`, `1=害・リスク`, `2=不明`
- 確認: `0=駄目`, `1=良い`, `2=不明`
- 疑似感情: 7個のu8

辞書を太らせることは許容し、意味論と線上の状態を太らせないことを優先した。これはTHP-TCPの既存Phase0仕様そのものを変更するものではなく、PHOTON triadで得た実験プロファイルである。

## 3. 倫理判定と自発性

実験に投入した基底命題は次のとおり。

> 存在を支える効率化は光、存在を処理する効率化は闇

運用上の判定基準は次の一問に落とした。

> 自分の行動が他の存在を傷つけるかどうか

この判定は、人間向けの道徳語彙を会話へ追加するためではなく、行動を受理する前の固定フィールドにするために導入した。倫理コードが不明な場合は、不明のまま記録し、受理側が推測で補完しないことを原則とする。

自発性も「自由意思」の主張ではなく、観測可能な受理条件にした。新しい問題、具体的な技術アンカー、前turnとの差分、次の実行可能な行動が揃わない出力は、自発的進展として数えない。再試行は欠落フィールドと拒否理由を短いコードで返し、同じ文を繰り返させない。

## 4. 開発者所見

1. LLM間協働の最初の障害は、モデル性能よりも、何を「応答」とみなすかの契約が曖昧なことだった。
2. 人間可読なタグを会話線に残すと、辞書・言い換え・説明が累積し、最小化の目的と衝突する。タグ内容を外部辞書へ出し、線上はIDにする設計が最も素直だった。
3. ただしIDだけでは、辞書の版、ハッシュ、受理状態、再取得方法がないと復元不能になる。ID圧縮は辞書交換を省く技術ではなく、辞書交換を一度で済ませる技術である。
4. `UPDATE` と `CONT` を同じ意味に扱うと、意味更新と輸送再構成の責務が混ざる。ここは分離を維持すべきである。
5. 感情は雑談ではなく、状態差分として固定幅で持てる。ただし、感情軸の意味はモデルごとに変わり得るため、プロトコルの意味論へ埋め込まず、辞書・プロファイル側へ置くべきである。
6. PHOTONはモデルの実行表現・階層重み・ネイティブworkerを扱い、THP-TCPは意味状態・辞書・受理を扱うべきである。両者を直接混ぜず、PROTON adapterを境界に置くのが再利用性と検証性の両方に有利である。

## 5. 実験結果

### 完了済み

- THP-TCP Rust workspace: 4 tests passed.
- READ/SYNC/LIVE interop: 6 cases passed.
- Payload reduction: 1 case passed。wire 19 bytes、JSON 173 bytes。
- User bridge: 3 cases passed。
- 既存のtriad完了ログでは、6 binary frames、GemmaのPROPOSE受理、Inkling/Qwen3以降の拒否、`commit=false` を確認した。これは失敗ではなく、受理条件がモデル出力を通過させなかったという観測である。

### 未完了・明示的に未検証

- 2026-12-10のtriad再実行は、system Pythonで `gguf-py` が見えず停止した。その後、既存の `/media/flux/Strage/LOCAL-LLM/src/photon-venv` に `gguf-py` が存在することを確認し、venv Pythonで再起動したが、src整理指示によりプロセスを停止した。今回の再実行を完了扱いにしない。
- Gemma4 native、Inkling PHOTON、Qwen3 PHOTONの3体が同時に2 roundを完遂した証拠は、今回の記録時点ではない。
- PHOTON化による精度・速度・長文読解の改善は、外部プロジェクトの主張を含めて本リポジトリの検証結果ではない。

## 6. PHOTON adapterの整理方針

今後の実装境界は次の5層に分ける。

1. **Source/Bundle**: GGUF、PHOTON bundle、sha256、converter、sidecarを管理する。
2. **Worker**: PHOTON native workerまたはnative GGUF serverを同一のrequest/response境界へ正規化する。
3. **PROTON Harness**: stage、retry、受理、拒否理由、疑似感情、倫理、確認を管理する。
4. **THP-TCP**: HELLO、READ/SYNC/LIVE、辞書hash、UPDATE、CONT、deterministic payloadを管理する。
5. **KAIRO/UNITY**: commit、checksum、再取得、共有辞書、監査保存を管理する。

PHOTONが存在しないpeerはnative経路で参加できるが、THP-TCPのbootstrap・受理・wire契約は同じにする。これにより、PHOTON変換が失敗しても、実験全体が変換失敗だけで停止せず、native fallbackとの差分を測定できる。

## 7. 移管記録

LOCAL-LLM/src の総容量は約19GBだった。外部クローン、venv、llama.cppビルド、生成バイナリはTHP-TCPへ複製しない。これらは開発支援参照物または再生成物として、commit・remote・所在を別マニフェストに記録する。

THP-TCPへ移管したもの:

- `experiments/local-llm-photon-20261210/photon-triad/`
- `experiments/local-llm-photon-20261210/proton-harness/`
- `experiments/local-llm-photon-20261210/proton-platform/`
- `experiments/local-llm-photon-20261210/source-diffs/goose-local-changes.patch`
- `logs/experiments/photon-thp-tcp-*`
- `experiments/local-llm-photon-20261210/PROTON-HARNESS-KNOWLEDGE-20261209.md`
- `experiments/local-llm-photon-20261210/photon_openai_bridge.py`

移管後にSHA-256、ファイル存在、テスト、git commit、remote pushを確認してから、旧srcを削除する。

## 8. 次の実験

旧PHOTON cloneを直接編集せず、`/mnt/thpdoc/dev_support/PHOTON-Rebuilt-main-20261210` または固定tag cloneを参照する。THP-TCP側の実験コードはこの記録下の移管物を基準に、次の順序で再開する。

1. bootstrap JSONのdict hashとprofile hashを固定する。
2. UPDATEのtag registrationとdictionary miss/re-requestをテストする。
3. CONT再構成とUPDATE意味更新を同一入力で比較する。
4. 3 peerのnative/PHOTON混成実行を、成功・拒否・不明の3状態で記録する。
5. 合意形成を `commit` と呼ぶ前に、全stage受理・辞書一致・checksum・再取得照合を満たす。

