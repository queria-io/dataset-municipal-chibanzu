"""自治体の筆ポリゴンを読み込み、原典ごとの出典情報を付ける。"""

import hashlib
import logging
from dataclasses import dataclass
from datetime import date, datetime, timezone
from io import BytesIO
from pathlib import Path, PurePosixPath
from urllib.request import Request
from zipfile import ZipFile

import pyarrow as pa
import pyarrow.parquet as pq
from pyproj import CRS, Transformer
import shapefile
from shapely import make_valid
from shapely.geometry import MultiPolygon, shape
from shapely.ops import transform

from shared.fetch import request


@dataclass(frozen=True)
class Source:
    city_code: str
    municipality_name: str
    title: str
    page_url: str
    download_url: str
    terms_url: str
    reference_date: date | None
    sha256: str
    layer_name: str
    source_epsg: int
    town_field: str
    chiban_field: str
    town_code_field: str | None = None


SOURCES = (
    Source(
        city_code="13215",
        municipality_name="国立市",
        title="国立市地番図",
        page_url="https://www.city.kunitachi.tokyo.jp/kurashi/zeikin/3/11887.html",
        download_url="https://www.opendata.metro.tokyo.lg.jp/kunitachi/132152_Chiban_Shape.zip",
        terms_url="https://portal.data.metro.tokyo.lg.jp/terms/",
        reference_date=date(2026, 1, 1),
        sha256="e4df4f96a8a41bac101d0eb3297e59820ce88dd25430d3f35cec0ba69038b315",
        layer_name="固定資産筆_評価分割解除",
        source_epsg=6677,
        town_field="大字コード",
        chiban_field="表示文字列",
    ),
    Source(
        city_code="01424",
        municipality_name="奈井江町",
        title="地番図〖奈井江町〗",
        page_url="https://www.harp.lg.jp/opendata/dataset/2277.html",
        download_url=(
            "https://www.harp.lg.jp/opendata/dataset/2277/resource/9722/"
            "%E5%9C%B0%E7%95%AA%E3%83%87%E3%83%BC%E3%82%BFR7.1.1.zip"
        ),
        terms_url="https://www.harp.lg.jp/opendata/terms.html",
        reference_date=date(2025, 1, 1),
        sha256="0cf0c7ff13ee9f416772e3a3303a005d5ea9f85907f0533446411262cc67e1fc",
        layer_name="chibandata",
        source_epsg=6680,
        town_field="azastring",
        chiban_field="chibanstri",
        town_code_field="azacode",
    ),
)

PARCEL_SCHEMA = pa.schema([
    ("source_id", pa.string()),
    ("source_row", pa.uint64()),
    ("city_code", pa.string()),
    ("town_code", pa.string()),
    ("town_name", pa.string()),
    ("chiban", pa.string()),
    ("geometry_wkb", pa.binary()),
])
SOURCE_SCHEMA = pa.schema([
    ("source_id", pa.string()),
    ("city_code", pa.string()),
    ("municipality_name", pa.string()),
    ("title", pa.string()),
    ("page_url", pa.string()),
    ("download_url", pa.string()),
    ("reference_date", pa.date32()),
    ("fetched_at", pa.timestamp("us", tz="UTC")),
    ("license_id", pa.string()),
    ("license_url", pa.string()),
    ("terms_url", pa.string()),
    ("processing", pa.string()),
    ("source_crs", pa.string()),
    ("sha256", pa.string()),
])
LOGGER = logging.getLogger(__name__)
MAX_ARCHIVE_BYTES = 32 * 1024 * 1024
MAX_MEMBER_BYTES = 128 * 1024 * 1024


def read_member(archive: ZipFile, name: str) -> bytes:
    member = archive.getinfo(name)
    if member.file_size > MAX_MEMBER_BYTES:
        raise ValueError(f"ZIP member exceeds size limit: {name}")
    return archive.read(member)


def read_source(source: Source, archive_bytes: bytes) -> list[dict]:
    with ZipFile(BytesIO(archive_bytes)) as archive:
        candidates = [
            name for name in archive.namelist()
            if PurePosixPath(name).name == f"{source.layer_name}.shp"
        ]
        if len(candidates) != 1:
            raise ValueError(f"{source.title}: expected exactly one parcel layer")
        layer = candidates[0].removesuffix(".shp")
        crs = CRS.from_wkt(read_member(archive, f"{layer}.prj").decode("utf-8-sig"))
        if crs.to_epsg() != source.source_epsg:
            raise ValueError(f"{source.title}: unexpected source CRS {crs.name}")
        project = Transformer.from_crs(crs, 4326, always_xy=True).transform
        with shapefile.Reader(
            shp=BytesIO(read_member(archive, f"{layer}.shp")),
            shx=BytesIO(read_member(archive, f"{layer}.shx")),
            dbf=BytesIO(read_member(archive, f"{layer}.dbf")),
            encoding="cp932",
        ) as reader:
            if reader.shapeType != shapefile.POLYGON:
                raise ValueError(f"{source.title}: expected a polygon shapefile")
            fields = [source.town_field, source.chiban_field]
            if source.town_code_field:
                fields.append(source.town_code_field)
            rows = [
                {
                    "source_id": source.city_code,
                    "source_row": record.record.oid + 1,
                    "city_code": source.city_code,
                    "town_code": clean_text(record.record[source.town_code_field])
                    if source.town_code_field else None,
                    "town_name": clean_text(record.record[source.town_field]),
                    "chiban": clean_text(record.record[source.chiban_field]),
                    "geometry_wkb": polygon_wkb(record.shape, project),
                }
                for record in reader.iterShapeRecords(fields=fields)
            ]
    if not rows:
        raise ValueError(f"{source.title}: parcel layer contains no records")
    return rows


def clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip() or None


def polygon_parts(geometry):
    if geometry.geom_type == "Polygon":
        yield geometry
    elif geometry.geom_type in {"MultiPolygon", "GeometryCollection"}:
        for part in geometry.geoms:
            yield from polygon_parts(part)


def polygon_wkb(source_shape, project) -> bytes | None:
    if source_shape.shapeType == shapefile.NULL:
        return None
    geometry = shape(source_shape.__geo_interface__)
    if not geometry.is_valid:
        geometry = make_valid(geometry)
    if geometry.geom_type not in {"Polygon", "MultiPolygon"}:
        geometry = MultiPolygon(list(polygon_parts(geometry)))
    if geometry.is_empty:
        return None
    return transform(project, geometry).wkb


def write_staging(directory: Path) -> None:
    sources = []
    with pq.ParquetWriter(directory / "parcel.parquet", PARCEL_SCHEMA) as parcels:
        for source in SOURCES:
            archive = request(
                Request(source.download_url),
                lambda response: response.read(MAX_ARCHIVE_BYTES + 1),
                timeout=30,
            )
            if len(archive) > MAX_ARCHIVE_BYTES:
                raise ValueError(f"{source.title}: download exceeds size limit")
            digest = hashlib.sha256(archive).hexdigest()
            if digest != source.sha256:
                raise ValueError(
                    f"{source.title}: archive changed (SHA-256: {digest}); "
                    "verify the reference date and update the source definition"
                )
            fetched_at = datetime.now(timezone.utc)
            rows = read_source(source, archive)
            parcels.write_table(pa.Table.from_pylist(rows, schema=PARCEL_SCHEMA))
            sources.append({
                "source_id": source.city_code,
                "city_code": source.city_code,
                "municipality_name": source.municipality_name,
                "title": source.title,
                "page_url": source.page_url,
                "download_url": source.download_url,
                "reference_date": source.reference_date,
                "fetched_at": fetched_at,
                "license_id": "CC-BY-4.0",
                "license_url": "https://creativecommons.org/licenses/by/4.0/deed.ja",
                "terms_url": source.terms_url,
                "processing": "筆ポリゴンを抽出し、自己交差等のある形状を修正して経緯度に変換。",
                "source_crs": f"EPSG:{source.source_epsg}",
                "sha256": digest,
            })
            missing = sum(row["geometry_wkb"] is None for row in rows)
            LOGGER.info("%s: %s 画地（形状なし %s）", source.municipality_name, len(rows), missing)
    pq.write_table(pa.Table.from_pylist(sources, schema=SOURCE_SCHEMA), directory / "source.parquet")
