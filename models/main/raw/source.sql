{% set stage_dir = env_var('MUNICIPAL_CHIBANZU_STAGE', 'data/staging') | replace("'", "''") %}

select
    source_id,
    city_code,
    municipality_name,
    title,
    page_url,
    download_url,
    reference_date,
    fetched_at,
    license_id,
    license_url,
    terms_url,
    processing,
    source_crs,
    sha256,
    distribution_page_url,
    distribution_terms_url,
    terms_asset_sha256
from read_parquet('{{ stage_dir }}/source.parquet')
order by city_code, source_id
