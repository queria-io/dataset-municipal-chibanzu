"""Check that a source no longer distributed is carried over from the published tables."""

from dataclasses import replace
from datetime import date, datetime, timezone

import duckdb
import pytest

from pipelines.parcel import read_published
from pipelines.sources import SOURCES

SOURCE = replace(SOURCES[0], city_code="99999", sha256="a" * 64, reference_date=date(2025, 1, 1), published_rows=2)
FETCHED_AT = datetime(2026, 12, 7, 21, 42, 51, 874919, tzinfo=timezone.utc)


def catalog(digest: str = SOURCE.sha256) -> duckdb.DuckDBPyConnection:
    connection = duckdb.connect()
    connection.install_extension("spatial")
    connection.load_extension("spatial")
    connection.execute("ATTACH ':memory:' AS published")
    connection.execute("CREATE TABLE published.main.source (source_id VARCHAR, sha256 VARCHAR, fetched_at TIMESTAMPTZ)")
    connection.execute("INSERT INTO published.main.source VALUES ('99999', ?, ?)", [digest, FETCHED_AT])
    connection.execute("""
        CREATE TABLE published.main.parcel AS
        SELECT * REPLACE (source_row::UBIGINT AS source_row, st_geomfromtext(geometry) AS geometry) FROM (VALUES
            ('99999', 2, '99999', '004', '東', '1-2', NULL),
            ('99999', 1, '99999', '004', '東', '1-1', 'POLYGON ((0 0, 1 0, 1 1, 0 0))'),
            ('88888', 1, '88888', NULL, '西', '1', NULL)
        ) AS t(source_id, source_row, city_code, town_code, town_name, chiban, geometry)
    """)
    return connection


def test_rows_keep_their_numbers_and_the_original_fetch_time():
    rows, fetched_at = read_published(SOURCE, catalog())
    assert [(row["source_row"], row["chiban"], row["geometry_wkb"] is None) for row in rows] == [
        (1, "1-1", False), (2, "1-2", True)]
    assert fetched_at == FETCHED_AT


def test_a_different_published_file_stops_the_build():
    with pytest.raises(ValueError, match="differs from the source definition"):
        read_published(SOURCE, catalog(digest="b" * 64))


def test_missing_parcels_stop_the_build():
    with pytest.raises(ValueError, match="expected 3 published parcels, found 2"):
        read_published(replace(SOURCE, published_rows=3), catalog())
