{% set stage_dir = env_var('MUNICIPAL_CHIBANZU_STAGE', 'data/staging') | replace("'", "''") %}
{% if target.name == 'fdl' %}
    {{ config(pre_hook="SET ducklake_target_file_size = '32 MiB'") }}
{% endif %}

select
    source_id,
    source_row,
    city_code,
    town_code,
    town_name,
    chiban,
    st_geomfromwkb(geometry_wkb) as geometry
from read_parquet('{{ stage_dir }}/parcel.parquet')
order by city_code, source_id, source_row
