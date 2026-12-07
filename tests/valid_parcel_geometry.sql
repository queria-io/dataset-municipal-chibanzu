select source_id, source_row
from {{ ref('parcel') }}
where geometry is not null
    and (
        st_geometrytype(geometry) not in ('POLYGON', 'MULTIPOLYGON')
        or not st_isvalid(geometry)
        or st_isempty(geometry)
    )
