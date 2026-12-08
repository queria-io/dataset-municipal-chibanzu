{{ config(materialized='ephemeral') }}

-- 自治体地番図の区画に、照合のキー（町字・地番）を付ける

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
