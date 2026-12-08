-- 法務省の登記所備付地図の任意座標の筆と、自治体の地番図の区画を、町字と地番で 1 対 1 に結ぶ。
-- 両側でキーが一意（法務省側は全座標系で判定）、自治体側に形がある組だけを残す。
-- 政令指定都市は区のコードで照合する。

with municipal as (
    select
        source_id,
        source_row,
        city_code,
        town_name,
        chiban,
        geometry,
        {{ town_key('town_name') }} as town,
        {{ lot_key('chiban') }} as lot
    from {{ ref('parcel') }}
),

municipal_keys as (
    select source_id, city_code, town, lot
    from municipal
    group by all
    having count(*) = 1 and count(geometry) = 1
),

official as (
    select
        file,
        fude_id,
        city_code,
        oaza,
        chome,
        koaza,
        yobi,
        chiban,
        crs,
        source_sha256,
        {{ town_key('concat(oaza, chome, koaza, yobi)') }} as town,
        {{ lot_key('chiban') }} as lot
    from geospatial.chizu.parcel
    where city_code in (select distinct city_code from {{ ref('parcel') }})
),

official_keys as (
    select city_code, town, lot
    from official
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
    m.source_row,
    m.town_name as municipal_town_name,
    m.chiban as municipal_chiban,
    m.geometry,
    o.source_sha256 as official_source_sha256,
    f.url as official_source_url
from official as o
join official_keys using (city_code, town, lot)
join municipal_keys as k using (city_code, town, lot)
join municipal as m using (source_id, city_code, town, lot)
left join geospatial.chizu.source_file as f on f.sha256 = o.source_sha256
where o.crs = '任意座標系'
  and o.town <> ''
  and regexp_full_match(o.lot, '[0-9]+(-[0-9]+)*|[0-9]+-[イロ][0-9]*')
order by o.city_code, o.file, o.fude_id
