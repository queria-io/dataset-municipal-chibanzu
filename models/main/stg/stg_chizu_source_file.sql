{{ config(materialized='ephemeral') }}

-- 法務省の登記所備付地図の原典ファイル（Queria の geospatial）

select sha256, source_url as url
from geospatial.cadastral_maps.source_files
