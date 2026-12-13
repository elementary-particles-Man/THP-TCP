# THP-TCP × Pixel 可逆圧縮仮説

Status: 実験仮説。正式なTHP-TCP token table、CBOR field table、Phase0 wireを変更しない。

参照したPixelは `Summer110622/Pixel` の MIT license、revision
`a9c0a1a09308fb5c6a64fe43fceeafa5548e7c01` である。PixelはUTF-8 byteを3個ずつRGB tripletへ可逆にまとめ、BPE/WordPiece語彙を使わずに小型Transformerへ入力する研究実装である。ただしRGB化はbyteの再配置であり、意味圧縮でもentropy削減でもない。README自身も、RGB packingは可逆なgroupingであり、semantic compressionや性能向上の証明ではないと限定している。

QOIは `phoboslab/qoi` の MIT license、revision
`ffb2d2cb74a1de60819b21b939f7209aa53e91c1` を参照した。QOIは固定header、index/RLE/delta/RGB chunk、end markerからなる単純なlossless RGB/RGBA codecであり、今回の検証では公式 `qoi.h` を外部参照としてコンパイルし、Pixel梱包後のRGB列を完全復元した。

## 仮説

THP-TCPの通常通信を、モデル固有のtokenizerや「token organizer」に依存せず、次の順で表せるかを検証する。

```text
意味状態 → 共有辞書ID/差分 → deterministic CBOR → 必要なら可逆byte codec
```

Pixel型のRGB tripletは、最後のcodecへ渡す前の梱包候補に過ぎない。辞書hash、state_id、delta_seq、UPDATE/CONTの意味境界、miss時のREAD/SYNC repairは削除してはならない。これを削ると、byte数は減っても意味復元不能になる。

「tokenizerを捨てる」の意味は、THP-TCP wireがQwen/Gemma等の内部token IDを要求しないことと定義する。モデル内部のtokenizerを消せること、Pixelのbyte groupingで意味辞書を消せることは、この実験からは導けない。

## 可逆性の受理条件

codec候補は次をすべて満たす場合だけ実験プロファイルとして受理する。

1. `decode(encode(payload)) == payload` をbyte単位で満たす。
2. Pixel padding長、画像の幅・高さ、codec、codec設定を復元できる。
3. 圧縮後の全envelope（長さ・hash・nonce・codec識別子を含む）が、rawまたはdeterministic CBORより小さい。
4. 圧縮失敗、辞書miss、復元hash不一致をLIVE継続ではなくREAD/SYNC/ERRORへ落とせる。
5. 暗号化後の高entropy payloadへ画像codecを強制しない。

## 2026-12-10 実測

ホストの `/usr/bin/magick`（AVIF delegate: libheif 1.23.6相当）とQOI公式参照実装で、byte列をRGB tripletへ詰め、codecを生成してRGBを復元した。AVIFは `quality=100` と `heic:lossless=true` を指定したが、今回の経路ではbyte完全一致にならなかった。これはAVIF規格全体の不可能性ではなく、採用したencoder経路の不合格記録である。

| payload | raw | zstd -19 | xz -9e | QOI | QOI完全一致 | AVIF候補 | AVIF完全一致 | lossless WebP | WebP完全一致 |
|---|---:|---:|---:|---:|:---:|---:|:---:|---:|:---:|
| 小型LIVE相当 | 130 | 65 | 124 | 178 | yes | 418 | no | 194 | yes |
| 反復context | 30,720 | 84 | 200 | 19,520 | yes | 12,054 | no | 150 | yes |
| 暗号化相当random | 8,192 | 8,206 | 8,260 | 10,944 | yes | 6,155 | no | 8,332 | yes |
| 正規化辞書snapshot | 48,640 | 680 | — | 52,694 | yes | 19,431 | no | 1,710 | yes |

この測定だけから「AVIFが常に大きい／小さい」とは結論しない。結論できるのは、現在のAVIF経路はTHP-TCPのlossless受理条件を満たさず、QOIは完全復元するがzstd/WebPよりサイズが大きく、zstdは反復する意味payloadで特に強い、ということだけである。QOIは速度・実装サイズ・ストリーミング簡易性を優先する低依存profileには価値があるが、サイズ最小profileの第一候補にはならない。Tagger/PIGの正規化辞書を正式入力にした測定は、現時点では両リポジトリの所在・revisionがこのworkspaceの開発支援inventoryに無いため、ここでは代表的な正規化snapshotで代替した。画像形式ではJPEG XLも可逆対応候補だが、現ホストに検証可能なencoder/decoderが無いため未判定である。

## THP-TCPへの暫定提案

- bootstrap JSONは残す。仕様、token table、CBOR table、辞書世代、codec profileのhashを交換する。
- LIVEの意味payloadは、共有辞書IDと最小deltaを先に作り、generic compressionはその後に適用する。
- `COMP_PROFILE` は正式token追加ではなく、実験範囲ではexperimental/private profileとして、`raw`、`zstd`、`qoi-rgb`、`webp-lossless`、`avif-lossless-candidate`、`jxl-lossless-candidate`をnegotiationする。
- Tagger/PIGの共通正規化後辞書は、意味ID・辞書世代・resolution・entry count・padding長・復元hashを外側のmetadataに固定し、辞書byte列だけをPixel/QOI等のcarrier候補へ渡す。辞書IDの意味をcodecから推測させない。
- codecは推測で選ばず、同一payloadのraw/envelope後サイズとround-trip hashを記録し、最小のものだけを使う。小さいpayloadではcodec headerが勝つため、threshold未満はrawのままにする。
- Pixel packingはwire意味層の代わりにしない。意味は辞書とstate delta、Pixelはbyte carrier候補である。

## 実験ログとの関係

同日PHOTON triadでは、Qwen3-4B PHOTONを3役へ分け、上記仮説を含むTHP-TCP命題を3ラウンド（9ターン）投入した。三体のworker起動、GPUロード、bootstrap/frame生成は完了したが、モデルがJSON/UPDATEの意味核を自発生成せず、受理は0件だった。このログは通信輸送の成功であって、AI間の合意形成成功ではない。次回はモデル境界をさらに2フィールドへ縮め、補完された倫理・極性・ASM・感情を「model出力」と混同しない計測を追加する。
