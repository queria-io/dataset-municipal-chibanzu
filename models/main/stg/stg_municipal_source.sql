{{ config(materialized='ephemeral') }}

-- 自治体地番図の出典の案内ページ

select source_id, page_url
from {{ ref('source') }}
