{{ config(materialized='ephemeral') }}

-- 法務省の登記所備付地図の原典ファイル（Queria の geospatial）

select sha256, url
from geospatial.chizu.source_file
