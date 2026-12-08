{{ config(materialized='ephemeral') }}

-- 法務省の登記所備付地図（Queria の geospatial）の筆のうち、自治体地番図のある市区町村・区のものに、
-- 照合のキー（町字・地番）を付ける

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
