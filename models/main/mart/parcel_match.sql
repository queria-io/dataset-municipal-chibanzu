-- 法務省の登記所備付地図の任意座標の筆と、自治体の地番図の区画を、町字と地番で 1 対 1 に結ぶ。
-- 両側でキーが一意（法務省側は全座標系で判定）、自治体側に形がある組だけを残す。
-- 政令指定都市は区のコードで照合する。

with municipal_keys as (
    select source_id, city_code, town, lot
    from {{ ref('stg_municipal_parcel') }}
    group by all
    having count(*) = 1 and count(geometry) = 1
),

official_keys as (
    select city_code, town, lot
    from {{ ref('stg_chizu_parcel') }}
    group by all
    having count(*) = 1
)

select
    o.file,
    o.fude_id,
    o.city_code,
    o.oaza,
    o.chome,
    o.koaza,
    o.yobi,
    o.chiban,
    case when regexp_full_match(o.lot, '[0-9]+(-[0-9]+)*') then '数字' else 'イロ' end as chiban_form,
    m.source_id,
    ms.page_url as municipal_source_url,
    m.source_row,
    m.town_name as municipal_town_name,
    m.chiban as municipal_chiban,
    m.geometry,
    o.source_sha256 as official_source_sha256,
    f.url as official_source_url
from {{ ref('stg_chizu_parcel') }} as o
join official_keys using (city_code, town, lot)
join municipal_keys as k using (city_code, town, lot)
join {{ ref('stg_municipal_parcel') }} as m using (source_id, city_code, town, lot)
join {{ ref('stg_municipal_source') }} as ms using (source_id)
left join {{ ref('stg_chizu_source_file') }} as f on f.sha256 = o.source_sha256
where o.crs = '任意座標系'
  and o.town <> ''
  and regexp_full_match(o.lot, '[0-9]+(-[0-9]+)*|[0-9]+-[イロ][0-9]*')
order by o.city_code, o.file, o.fude_id
