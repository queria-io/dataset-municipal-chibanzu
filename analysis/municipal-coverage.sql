-- Queria 本番: queria sql -f analysis/municipal-coverage.sql
--
-- 公開前に手元の DuckDB で測る場合は、Queria の Python クライアントで
-- geospatial を読み取り専用で接続し、municipal_chibanzu を手元のファイルに割り当てる。
-- uv run --no-project --with queria python - <<'PY'
-- from pathlib import Path
-- import queria
--
-- local = Path("data/municipal_chibanzu.duckdb").resolve(strict=True)
-- path = str(local).replace("'", "''")
-- with queria.connect() as connection:
--     connection.execute(f"ATTACH '{path}' AS municipal_chibanzu (READ_ONLY)")
--     connection.attach("queria/geospatial")
--     connection.sql(Path("analysis/municipal-coverage.sql").read_text()).show()
-- PY
--
-- 両方の地図で町字と地番が一意に対応する任意座標の筆だけを数える。
-- 地番は数字だけのもの（1-2）と、枝番がイ・ロで始まるもの（1-イ、1-ロ2）を照合する。
-- 半角のｲ・ﾛは全角にそろえ、仮名と数字はそのまま残す。
-- 法務省側の重複は全座標系で判定する。市の集計は出典IDで行い、
-- 政令指定都市の地番照合には区のコードを使う。
with municipal_keys as (
    select
        source_id,
        city_code,
        replace(
            replace(
                translate(regexp_replace(town_name, '^大字', ''), '０１２３４５６７８９　', '0123456789 '),
                ' ',
                ''
            ),
            'ヶ',
            'ケ'
        ) as town,
        replace(
            translate(trim(chiban), '０１２３４５６７８９－　ｲﾛ', '0123456789- イロ'),
            ' ',
            ''
        ) as lot,
        count(*) as municipal_rows,
        count(geometry) as municipal_shapes
    from municipal_chibanzu.main.parcel
    group by 1, 2, 3, 4
),

municipal_areas as (
    select source_id, city_code, sum(municipal_rows) as municipal_rows
    from municipal_keys
    group by 1, 2
),

official_keys as (
    select
        city_code,
        replace(
            replace(
                translate(
                    regexp_replace(concat(larger_section_town, chome, small_administrative_unit, spare), '^大字', ''),
                    '０１２３４５６７８９　',
                    '0123456789 '
                ),
                ' ',
                ''
            ),
            'ヶ',
            'ケ'
        ) as town,
        replace(
            translate(trim(land_number), '０１２３４５６７８９－　ｲﾛ', '0123456789- イロ'),
            ' ',
            ''
        ) as lot,
        count(*) as official_rows,
        count(geometry) as public_rows,
        count(*) filter (where coordinate_system = '任意座標系') as arbitrary_rows
    from geospatial.cadastral_maps.parcels
    -- 全国の筆テーブルから対象自治体・区だけを読む。
    where city_code in (
        '01395', '01424', '11222', '13215', '22211',
        '23101', '23102', '23103', '23104', '23105', '23106', '23107', '23108',
        '23109', '23110', '23111', '23112', '23113', '23114', '23115', '23116',
        '26101', '26102', '26103', '26104', '26105', '26106',
        '26107', '26108', '26109', '26110', '26111',
        '26209', '27228', '28210', '29201', '34207'
    )
    group by 1, 2, 3
),

area_coverage as (
    select
        a.source_id,
        a.city_code,
        a.municipal_rows,
        coalesce(sum(o.official_rows), 0)::bigint as official_rows,
        coalesce(sum(o.public_rows), 0)::bigint as public_rows,
        coalesce(sum(o.arbitrary_rows), 0)::bigint as arbitrary_rows,
        coalesce(sum(o.arbitrary_rows) filter (
            where o.official_rows = 1
              and m.municipal_rows = 1
              and m.municipal_shapes = 1
              and o.town <> ''
              and regexp_full_match(o.lot, '[0-9]+(-[0-9]+)*|[0-9]+-[イロ][0-9]*')
        ), 0)::bigint as matched_rows
    from municipal_areas a
    left join official_keys o using (city_code)
    left join municipal_keys m
        on a.source_id = m.source_id
        and o.city_code = m.city_code
        and o.town = m.town
        and o.lot = m.lot
    group by a.source_id, a.city_code, a.municipal_rows
)

select
    s.city_code,
    s.municipality_name,
    s.reference_date,
    sum(a.municipal_rows)::bigint as municipal_rows,
    sum(a.official_rows)::bigint as official_rows,
    sum(a.public_rows)::bigint as public_rows,
    sum(a.arbitrary_rows)::bigint as arbitrary_rows,
    sum(a.matched_rows)::bigint as matched_rows,
    sum(a.arbitrary_rows - a.matched_rows)::bigint as residual_rows,
    round(100.0 * sum(a.matched_rows) / nullif(sum(a.arbitrary_rows), 0), 2) as matched_pct
from area_coverage a
join municipal_chibanzu.main.source s using (source_id)
group by s.city_code, s.municipality_name, s.reference_date
order by s.city_code;
