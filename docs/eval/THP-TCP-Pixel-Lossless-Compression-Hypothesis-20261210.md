# THP-TCP × Pixel 可逆圧縮仮説

Status: 実験仮説。正式なTHP-TCP token table、CBOR field table、Phase0 wireを変更しない。

参照したPixelは `Summer110622/Pixel` の MIT license、revision
`a9c0a1a09308fb5c6a64fe43fceeafa5548e7c01` である。PixelはUTF-8 byteを3個ずつRGB tripletへ可逆にまとめ、BPE/WordPiece語彙を使わずに小型Transformerへ入力する研究実装である。ただしRGB化はbyteの再配置であり、意味圧縮でもentropy削減でもない。README自身も、RGB packingは可逆なgroupingであり、semantic compressionや性能向上の証明ではないと限定している。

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

ホストの `/usr/bin/magick`（AVIF delegate: libheif 1.23.6相当）で、byte列をRGB PPMへ詰め、AVIF候補を生成してRGBを復元した。AVIFは `quality=100` と `heic:lossless=true` を指定したが、今回の経路ではbyte完全一致にならなかった。これはAVIF規格全体の不可能性ではなく、採用したencoder経路の不合格記録である。

| payload | raw | zstd -19 | xz -9e | AVIF候補 | AVIF byte完全一致 | lossless WebP | WebP完全一致 |
|---|---:|---:|---:|---:|:---:|---:|:---:|
| 小型LIVE相当 | 130 | 65 | 124 | 418 | no | 194 | yes |
| 反復context | 30,720 | 84 | 200 | 12,054 | no | 150 | yes |
| 暗号化相当random | 8,192 | 8,206 | 8,260 | 6,155 | no | 8,332 | yes |

この測定だけから「AVIFが常に大きい／小さい」とは結論しない。結論できるのは、現在のAVIF経路はTHP-TCPのlossless受理条件を満たさず、zstdは反復する意味payloadで強く、暗号化相当データではいずれの汎用lossless codecも利益がほぼない、ということだけである。画像形式ではJPEG XLも可逆対応候補だが、現ホストに検証可能なencoder/decoderが無いため未判定である。

## THP-TCPへの暫定提案

- bootstrap JSONは残す。仕様、token table、CBOR table、辞書世代、codec profileのhashを交換する。
- LIVEの意味payloadは、共有辞書IDと最小deltaを先に作り、generic compressionはその後に適用する。
- `COMP_PROFILE` は正式token追加ではなく、実験範囲ではexperimental/private profileとして、`raw`、`zstd`、`webp-lossless`、`avif-lossless-candidate`、`jxl-lossless-candidate`をnegotiationする。
- codecは推測で選ばず、同一payloadのraw/envelope後サイズとround-trip hashを記録し、最小のものだけを使う。小さいpayloadではcodec headerが勝つため、threshold未満はrawのままにする。
- Pixel packingはwire意味層の代わりにしない。意味は辞書とstate delta、Pixelはbyte carrier候補である。

## 実験ログとの関係

同日PHOTON triadでは、Qwen3-4B PHOTONを3役へ分け、上記仮説を含むTHP-TCP命題を3ラウンド（9ターン）投入した。三体のworker起動、GPUロード、bootstrap/frame生成は完了したが、モデルがJSON/UPDATEの意味核を自発生成せず、受理は0件だった。このログは通信輸送の成功であって、AI間の合意形成成功ではない。次回はモデル境界をさらに2フィールドへ縮め、補完された倫理・極性・ASM・感情を「model出力」と混同しない計測を追加する。
