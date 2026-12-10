{{ config(materialized='ephemeral') }}

-- 法務省の登記所備付地図（Queria の geospatial）の筆のうち、自治体地番図のある市区町村・区のものに、
-- 照合のキー（町字・地番）を付ける

select
    file,
    parcel_id as fude_id,
    city_code,
    larger_section_town as oaza,
    chome,
    small_administrative_unit as koaza,
    spare as yobi,
    land_number as chiban,
    coordinate_system as crs,
    source_sha256,
    {{ town_key('concat(larger_section_town, chome, small_administrative_unit, spare)') }} as town,
    {{ lot_key('land_number') }} as lot
from geospatial.cadastral_maps.parcels
where city_code in (select distinct city_code from {{ ref('parcel') }})
