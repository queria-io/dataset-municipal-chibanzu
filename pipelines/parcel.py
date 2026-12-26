"""自治体の筆ポリゴンを読み込み、原典ごとの出典情報を付ける。"""

import hashlib
import logging
import os
import shutil
from contextlib import ExitStack
from datetime import datetime, timezone
from http.client import IncompleteRead
from itertools import islice
from pathlib import Path, PurePosixPath
from tempfile import TemporaryFile
from urllib.request import Request
from zipfile import ZipFile

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
from pyproj import CRS, Transformer
import shapefile
from shapely import make_valid
from shapely.geometry import MultiPolygon, shape
from shapely.ops import transform

from pipelines.sources import SOURCES, Source
from shared.fetch import request


PARCEL_SCHEMA = pa.schema([
    ("source_id", pa.string()),
    ("source_row", pa.int64()),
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
    ("distribution_page_url", pa.string()),
    ("distribution_terms_url", pa.string()),
    ("terms_asset_sha256", pa.string()),
])
PUBLISHED = "https://data.queria.io/datasets/queria/municipal_chibanzu"
LOGGER = logging.getLogger(__name__)
MAX_ARCHIVE_BYTES = 192 * 1024 * 1024
MAX_MEMBER_BYTES = 512 * 1024 * 1024
CHUNK_BYTES = 1024 * 1024
ROWS_PER_BATCH = 8192


def checked_member(archive: ZipFile, name: str):
    member = archive.getinfo(name)
    if member.file_size > MAX_MEMBER_BYTES:
        raise ValueError(f"ZIP member exceeds size limit: {name}")
    return member


def open_member(archive, name, stack):
    target = stack.enter_context(TemporaryFile())
    with archive.open(checked_member(archive, name)) as member:
        shutil.copyfileobj(member, target, CHUNK_BYTES)
    target.seek(0)
    return target


def read_source(source: Source, archive_path: Path):
    with ZipFile(archive_path, metadata_encoding="cp932") as archive, ExitStack() as stack:
        candidates = [
            name for name in archive.namelist()
            if name.endswith(".shp")
            and (source.layer_name is None or PurePosixPath(name).stem == source.layer_name)
        ]
        if len(candidates) != 1:
            raise ValueError(f"{source.title}: expected exactly one parcel layer")
        layer = candidates[0].removesuffix(".shp")
        crs = CRS.from_wkt(archive.read(checked_member(archive, f"{layer}.prj")).decode("utf-8-sig"))
        if crs.to_epsg() != source.source_epsg:
            raise ValueError(f"{source.title}: unexpected source CRS {crs.name}")
        project = Transformer.from_crs(crs, 4326, always_xy=True).transform
        with shapefile.Reader(
            shp=open_member(archive, f"{layer}.shp", stack),
            shx=open_member(archive, f"{layer}.shx", stack),
            dbf=open_member(archive, f"{layer}.dbf", stack),
            encoding="cp932",
        ) as reader:
            if reader.shapeType != shapefile.POLYGON:
                raise ValueError(f"{source.title}: expected a polygon shapefile")
            fields = [source.town_field, source.chiban_field]
            fields.extend(
                field for field in (source.town_code_field, source.small_area_field, source.city_code_field)
                if field
            )
            for record in reader.iterShapeRecords(fields=fields):
                attributes = record.record
                city_code = source.city_code
                if source.city_code_field:
                    city_code = clean_text(attributes[source.city_code_field])
                    if city_code not in (source.city_code, *source.ward_codes):
                        raise ValueError(f"{source.title}: unexpected administrative code {city_code!r}")
                town_name = clean_text(attributes[source.town_field])
                if source.small_area_field:
                    small_area = clean_text(attributes[source.small_area_field])
                    town_name = "".join(part for part in (town_name, small_area) if part) or None
                yield {
                    "source_id": source.city_code,
                    "source_row": record.record.oid + 1,
                    "city_code": city_code,
                    "town_code": clean_text(attributes[source.town_code_field])
                    if source.town_code_field else None,
                    "town_name": town_name,
                    "chiban": clean_text(attributes[source.chiban_field]),
                    "geometry_wkb": polygon_wkb(record.shape, project),
                }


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


def valid_polygon(geometry):
    if not geometry.is_valid:
        geometry = make_valid(geometry)
    if geometry.geom_type not in {"Polygon", "MultiPolygon"}:
        geometry = MultiPolygon(list(polygon_parts(geometry)))
    return geometry


def polygon_wkb(source_shape, project) -> bytes | None:
    if source_shape.shapeType == shapefile.NULL:
        return None
    geometry = valid_polygon(shape(source_shape.__geo_interface__))
    if geometry.is_empty:
        return None
    geometry = valid_polygon(transform(project, geometry))
    return None if geometry.is_empty else geometry.wkb


def checked_archive(source: Source, directory: Path) -> tuple[Path, str]:
    collection = os.getenv("MUNICIPAL_CHIBANZU_ARCHIVES")
    archive = Path(collection) / f"{source.city_code}.zip" if collection else None
    if archive is None or not archive.is_file():
        archive = directory / f"{source.city_code}.zip"

        def download(response):
            size = 0
            expected_size = response.headers.get("Content-Length")
            with archive.open("wb") as target:
                while chunk := response.read(CHUNK_BYTES):
                    size += len(chunk)
                    if size > MAX_ARCHIVE_BYTES:
                        raise ValueError(f"{source.title}: download exceeds size limit")
                    target.write(chunk)
            if expected_size is not None and size < int(expected_size):
                raise IncompleteRead(b"", int(expected_size) - size)

        request(Request(source.download_url), download, timeout=30)
    if archive.stat().st_size > MAX_ARCHIVE_BYTES:
        raise ValueError(f"{source.title}: download exceeds size limit")
    with archive.open("rb") as archive_file:
        digest = hashlib.file_digest(archive_file, "sha256").hexdigest()
    if digest != source.sha256:
        raise ValueError(
            f"{source.title}: archive changed (SHA-256: {digest}); "
            "verify the reference date and update the source definition"
        )
    return archive, digest


def published_catalog() -> duckdb.DuckDBPyConnection:
    """公開中のこのデータセットを `published` という名前で開く。"""
    connection = duckdb.connect(config={"custom_user_agent": os.getenv("QUERIA_USER_AGENT", "")})
    for extension in ("httpfs", "ducklake", "spatial"):
        connection.install_extension(extension)
        connection.load_extension(extension)
    connection.execute(
        f"ATTACH 'ducklake:{PUBLISHED}/metadata.db' AS published "
        f"(READ_ONLY, DATA_PATH '{PUBLISHED}/tables/', OVERRIDE_DATA_PATH true)"
    )
    return connection


def read_published(source: Source, connection: duckdb.DuckDBPyConnection) -> tuple[list[dict], datetime]:
    """公開中の表から、原典の画地と取得日時を読む。宣言した原典と違うか、画地が足りなければ止める。"""
    origin = connection.execute(
        "SELECT sha256, epoch_us(fetched_at) FROM published.main.source WHERE source_id = ?", [source.city_code]
    ).fetchall()
    if [digest for digest, _ in origin] != [source.sha256]:
        raise ValueError(f"{source.title}: published source differs from the source definition")
    cursor = connection.execute(
        """
        SELECT source_id, source_row::BIGINT AS source_row, city_code, town_code, town_name, chiban,
               st_aswkb(geometry)::BLOB AS geometry_wkb
        FROM published.main.parcel WHERE source_id = ? ORDER BY source_row
        """,
        [source.city_code],
    )
    rows = [dict(zip(PARCEL_SCHEMA.names, row, strict=True)) for row in cursor.fetchall()]
    if len(rows) != source.published_rows:
        raise ValueError(f"{source.title}: expected {source.published_rows} published parcels, found {len(rows)}")
    return rows, datetime.fromtimestamp(origin[0][1] / 1_000_000, timezone.utc)


def write_staging(directory: Path, input_sources: tuple[Source, ...] = SOURCES) -> None:
    sources = []
    with pq.ParquetWriter(directory / "parcel.parquet", PARCEL_SCHEMA) as parcels:
        for source in input_sources:
            if source.published_rows:
                with published_catalog() as connection:
                    kept, fetched_at = read_published(source, connection)
                records, digest = iter(kept), source.sha256
            else:
                archive, digest = checked_archive(source, directory)
                fetched_at = datetime.fromtimestamp(archive.stat().st_mtime, timezone.utc)
                records = read_source(source, archive)
            count = missing = 0
            while rows := list(islice(records, ROWS_PER_BATCH)):
                parcels.write_table(pa.Table.from_pylist(rows, schema=PARCEL_SCHEMA))
                count += len(rows)
                missing += sum(row["geometry_wkb"] is None for row in rows)
            if not count:
                raise ValueError(f"{source.title}: parcel layer contains no records")
            processing = "筆ポリゴンを抽出し、自己交差等のある形状を修正して経緯度に変換。"
            if source.distribution_page_url:
                processing = "国土交通省が共通仕様に変換した試作データを、Queriaが加工して作成。大字名と小字名を連結。" + processing
            if source.published_rows:
                processing += (
                    f"このファイルは配布が終わったため、{source.reference_date}時点の画地を"
                    "このデータセットの前のバージョンから引き継いで収録。"
                )
            sources.append({
                "source_id": source.city_code,
                "city_code": source.city_code,
                "municipality_name": source.municipality_name,
                "title": source.title,
                "page_url": source.page_url,
                "download_url": source.download_url,
                "reference_date": source.reference_date,
                "fetched_at": fetched_at,
                "license_id": source.license_id,
                "license_url": source.license_url,
                "terms_url": source.terms_url,
                "processing": processing,
                "source_crs": f"EPSG:{source.source_epsg}",
                "sha256": digest,
                "distribution_page_url": source.distribution_page_url,
                "distribution_terms_url": source.distribution_terms_url,
                "terms_asset_sha256": source.terms_asset_sha256,
            })
            LOGGER.info("%s: %s 画地（形状なし %s）", source.municipality_name, count, missing)
    pq.write_table(pa.Table.from_pylist(sources, schema=SOURCE_SCHEMA), directory / "source.parquet")
