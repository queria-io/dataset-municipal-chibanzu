# 自治体の地番図

自治体が公開している固定資産税の地番図を、市区町村・町字・地番で検索できるテーブルに整えます。

| 自治体・出典 | 原典の基準日 | 筆ポリゴンの件数 | 利用条件 |
| --- | --- | ---: | --- |
| [国立市地番図](https://www.city.kunitachi.tokyo.jp/kurashi/zeikin/3/11887.html) | 2026-01-01 | 36,431 | [東京都オープンデータ利用規約](https://portal.data.metro.tokyo.lg.jp/terms/) |
| [地番図〖奈井江町〗](https://www.harp.lg.jp/opendata/dataset/2277.html) | 2025-01-01 | 12,594 | [北海道オープンデータポータル利用規約](https://www.harp.lg.jp/opendata/terms.html) |

両方とも [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ja) です。再利用時は原典の名称・自治体・URL・ライセンスと、Queria が筆ポリゴンを抽出して経緯度に変換したことを表示してください。自治体は地番の配置を示すために地番図を作っています。自治体による利用上の注意は、表から参照できます。

## テーブル

| テーブル | 内容 |
| --- | --- |
| `municipal_chibanzu.main.parcel` | 1行が原典の1画地です。町字・地番は原典の値を収録し、前後の空白を除きます。形状は経度・緯度の順です。 |
| `municipal_chibanzu.main.source` | 原典の出典、基準日、取得日時、利用条件、座標系と配布ZIPのSHA-256です。 |

画地の行は `(source_id, source_row)` で識別します。同じ町字・地番の行が複数あることがあり、原典が更新されると行番号が変わる場合があります。国立市の原典で「大字コード」という名前の列には町字名が入っているため、`town_name` に収録しています。

## 自治体別データセットへの移行

初版は自治体の原典を直接読み込みます。読み込むレイヤー・座標系・列の対応は自治体ごとに `pipelines/parcel.py` で定義しています。自治体別データセットが同じ原典を収録したら、該当する自治体の取り込みをその公開テーブルの参照に切り替えます。切り替え時は、原典のSHA-256、件数、出典、形状を照合し、`main.parcel` と `main.source` の名前と列を維持します。同じ原典の行番号を引き継ぎ、同じ自治体の行は一方の供給元から読みます。

## ローカルでビルド

Python 3.13 と uv を使います。公式配布元からZIPを取得するため、ネットワーク接続が必要です。

```sh
uv sync --locked
uv run --locked python main.py --target local
```

ビルドとテストが通ると、`data/municipal_chibanzu.duckdb` に2テーブルができます。配布ZIPの内容が変わった場合はビルドを停止します。新しいZIPの基準日、座標系、列とライセンスを確認し、`pipelines/parcel.py` の原典設定を更新してください。
