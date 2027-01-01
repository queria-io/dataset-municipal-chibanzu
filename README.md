# 自治体の地番図

自治体が公開した固定資産税の地番図を、市区町村・町字・地番で検索できるテーブルに整えます。

## 収録範囲と出典

| 配布元 | 収録自治体 |
| --- | --- |
| 自治体の直接配布 | 国立市（2026-01-01基準）、奈井江町（2025-01-01基準） |
| [国土交通省「土地境界データ（地番現況図）」試作データ](https://www.mlit.go.jp/tochi_fudousan_kensetsugyo/tochi_fudousan_kensetsugyo_tk17_000001_00063.html) | ニセコ町、越谷市、磐田市、名古屋市、京都市、長岡京市、泉南市、加古川市、奈良市、福山市 |

国土交通省の試作ファイルは2025年版です。ファイル名の年は原典の基準日と区別し、試作データ作成に使った原典の基準日は空欄にしています。奈井江町は、2025年版のファイル（区画の形）の配布が終わり、今の配布ファイルは点だけになりました。ビルドのたびに、公開中の `main.parcel` から2025-01-01時点の画地を引き継ぎます。引き継いだことは `main.source` の `processing` に書いています。

ニセコ町は、町が原典の公開を終了した後も、国土交通省が配布している過去の試作データを収録しています。 [ニセコ町の公開案内](https://www.town.niseko.lg.jp/chosei/opendata/)

## 利用条件

再利用時は `main.source` に記載した原典の名称、自治体、URL、ライセンスと、Queria による加工内容を表示してください。試作データを使う場合は、自治体の出典に加え、国土交通省による共通仕様への変換と試作データのURLを表示してください。 [国土交通省の利用条件](https://www.mlit.go.jp/link.html)

京都市のデータを再利用する場合は、出典・加工表示とともに[京都市固定資産税（土地）地番図データ利用規約（原文）](licenses/f8d5244b788f417885adc1caf505dd8606b77640aa41d6fab14c13f6d3258a4e.docx)を併載してください。加古川市のデータを再利用する場合は、利用条件を明示してください。 [京都市の原典](https://data.city.kyoto.lg.jp/dataset/00677/) [加古川市の個別規約](https://opendata-api-kakogawa.jp/ckan/dataset/23514c57-f4ff-489f-82e7-332dbcf97e76/resource/9f52ea96-6e7f-4ad5-8eb2-b9c6313dcb2d/download/.pdf)

自治体は地番の配置を示すために参考図を作っています。境界や権利関係の確認には、登記所の資料をご利用ください。

## テーブル

| テーブル | 内容 |
| --- | --- |
| `municipal_chibanzu.main.parcel` | 1行が配布ファイルの1画地です。形状は経度・緯度の順です。政令指定都市は配布ファイルの区コードを保持します。 |
| `municipal_chibanzu.main.source` | 自治体の原典・共通仕様データの配布元、原典の基準日、取得日時、利用条件、座標系、配布ZIPのSHA-256です。 |
| `municipal_chibanzu.main.parcel_match` | 1行が法務省の登記所備付地図の任意座標系の1筆で、町字・地番で1対1に対応した自治体地番図の区画（`source_id`・`source_row`）と、その区画の形・法務省の原典URLを持ちます。形は自治体の参考図のものです。 |

画地の行は `(source_id, source_row)` で識別します。同じ町字・地番の行が複数あることがあり、配布ファイルが更新されると行番号が変わる場合があります。国立市の原典で「大字コード」という名前の列には町字名が入っているため、`town_name` に収録しています。試作データの `town_name` には、大字名と小字名をつないだ値を収録します。

## 自治体図で位置を補完できる筆数

対応した筆そのものは `main.parcel_match` で引けます。法務省の筆は `(file, fude_id)`、自治体地番図の区画は `(source_id, source_row)` で指します。ビルドは Queria の公開データセット `geospatial` を読みます。

```sql
select m.file, m.fude_id, m.chiban, m.geometry, s.page_url, m.official_source_url
from municipal_chibanzu.main.parcel_match m
join municipal_chibanzu.main.source s using (source_id)
where m.city_code = '13215'
```

次のSQLは、自治体図と法務省の登記所備付地図で町字・地番が双方で一意に対応し、自治体図の形状を参照できる任意座標の筆を数えます。政令指定都市では区単位で照合してから市単位に集計します。

照合する地番は、数字だけのもの（`1-2`）と、枝番が「イ」「ロ」で始まるもの（`4366-イ`、`5117-ロ1`）です。半角の「ｲ」「ﾛ」は全角にそろえ、仮名と数字は残します。`4366-イ` と `4366-ロ`、`5117-ロ1` と `5117-ロ2` は別の地番です。「内」を含む表記や複数の地番を並べた表記は照合しません。

```sh
uvx queria@latest sql -f analysis/municipal-coverage.sql
```

## ローカルでビルド

Python 3.13 と uv を使います。公式配布元からZIPを取得するため、ネットワーク接続が必要です。

```sh
uv sync --locked
uv run --locked python main.py --target local
```

`--select parcel_match` を付けると、原典を取り直さずに、カタログにある `main.parcel` から照合のテーブルだけを作り直します（公開は `scripts/build.sh python main.py --select parcel_match`）。

照合のSQLのテストは `uv run --locked pytest tests/python` で実行します。

ビルドとテストが通ると、`data/municipal_chibanzu.duckdb` に2テーブルができます。配布ZIPの内容が変わった場合はビルドを停止します。新しいZIPの基準日、座標系、列とライセンスを確認し、`pipelines/sources.py` の原典設定を更新してください。

配布が終わった原典は、`pipelines/sources.py` の設定に `published_rows`（画地の数）を書くと、配布ファイルを取得せずに公開中の表から引き継ぎます。公開中の `main.source` のSHA-256と画地の数が設定と違うと、ビルドを停止します。`source_row` と `fetched_at` は元の値を保ちます。

## 自治体別データセットへの移行

自治体別データセットが同じ原典を収録したら、該当する自治体の取り込みをその公開テーブルの参照に切り替えます。切り替え時は原典のSHA-256、件数、出典、形状を照合し、`main.parcel` と `main.source` の名前と列を維持します。同じ配布ファイルの行番号を引き継ぎ、同じ自治体の行は一方の供給元から読みます。

## ライセンス

このリポジトリのコードのライセンスは [FSL-1.1-MIT](LICENSE.md) です。自分や自社のために使う・動かす・直すのは自由で、同じものを他社向けのサービスとして提供することを禁じます。各バージョンは公開から 2 年たつと MIT License になります。データには適用されません。データの利用条件は、出典の説明を確認してください。

## 上流のバージョンの確認

通常の `scripts/build.sh` は、開始時に `geospatial` の公開版を一度だけ解決します。
実際に使うカタログの URL は FDL のコミットメッセージの `Upstream-geospatial` に記録します。
