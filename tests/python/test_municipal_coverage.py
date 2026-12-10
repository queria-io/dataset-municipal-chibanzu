"""Check analysis/municipal-coverage.sql against small in-memory tables."""

from pathlib import Path

import duckdb
import pytest

SQL = (Path(__file__).parents[2] / "analysis" / "municipal-coverage.sql").read_text()
SQUARE = "POLYGON((0 0, 1 0, 1 1, 0 1, 0 0))"


def coverage(municipal: list[tuple], official: list[tuple]) -> dict[str, tuple[int, int]]:
    """municipal: (source_id, city_code, town, chiban, has_shape); official: (city_code, larger_section_town, land_number, coordinate_system)."""
    con = duckdb.connect()
    con.execute("ATTACH ':memory:' AS municipal_chibanzu")
    con.execute("ATTACH ':memory:' AS geospatial")
    con.execute("CREATE SCHEMA geospatial.cadastral_maps")
    con.execute("CREATE TABLE municipal_chibanzu.main.source"
                " (source_id VARCHAR, city_code VARCHAR, municipality_name VARCHAR, reference_date DATE)")
    con.execute("CREATE TABLE municipal_chibanzu.main.parcel"
                " (source_id VARCHAR, city_code VARCHAR, town_name VARCHAR, chiban VARCHAR, geometry VARCHAR)")
    con.execute("CREATE TABLE geospatial.cadastral_maps.parcels (city_code VARCHAR,"
                " larger_section_town VARCHAR, chome VARCHAR, small_administrative_unit VARCHAR, spare VARCHAR,"
                " land_number VARCHAR, coordinate_system VARCHAR, geometry VARCHAR)")
    con.executemany("INSERT INTO municipal_chibanzu.main.source VALUES (?, ?, ?, NULL)",
                    [("13215", "13215", "国立市"), ("26100", "26100", "京都市")])
    con.executemany("INSERT INTO municipal_chibanzu.main.parcel VALUES (?, ?, ?, ?, ?)",
                    [(s, c, t, l, SQUARE if shape else None) for s, c, t, l, shape in municipal])
    con.executemany("INSERT INTO geospatial.cadastral_maps.parcels VALUES (?, ?, '', '', '', ?, ?, NULL)", official)
    rows = con.execute(SQL).fetchall()
    return {name: (arbitrary, matched) for _, name, _, _, _, _, arbitrary, matched, _, _ in rows}


ARB = "任意座標系"


def test_numeric_lots_still_match():
    assert coverage([("13215", "13215", "谷保", "1-2", True)],
                    [("13215", "谷保", "1-2", ARB)])["国立市"] == (1, 1)


@pytest.mark.parametrize("municipal, official", [
    ("4366-イ", "4366-イ"),
    ("5117-ロ1", "5117-ロ1"),
    ("4366-ｲ", "4366-イ"),
    ("５１１７－ロ１", "5117-ﾛ1"),
])
def test_iro_lots_match_across_widths(municipal, official):
    assert coverage([("13215", "13215", "谷保", municipal, True)],
                    [("13215", "谷保", official, ARB)])["国立市"] == (1, 1)


def test_i_and_ro_and_their_numbers_stay_separate():
    municipal = [("13215", "13215", "谷保", lot, True) for lot in ("4366-イ", "5117-ロ1")]
    official = [("13215", "谷保", lot, ARB) for lot in ("4366-ロ", "5117-ロ2")]
    assert coverage(municipal, official)["国立市"] == (2, 0)


def test_duplicates_on_either_side_are_excluded():
    official_dup = [("13215", "谷保", "1-イ", ARB), ("13215", "谷保", "1-イ", "公共座標9系")]
    assert coverage([("13215", "13215", "谷保", "1-イ", True)], official_dup)["国立市"] == (1, 0)
    municipal_dup = [("13215", "13215", "谷保", lot, True) for lot in ("1-イ", "1-ｲ")]
    assert coverage(municipal_dup, [("13215", "谷保", "1-イ", ARB)])["国立市"] == (1, 0)


def test_lots_without_shape_other_wards_and_other_forms_are_excluded():
    assert coverage([("13215", "13215", "谷保", "1-イ", False)],
                    [("13215", "谷保", "1-イ", ARB)])["国立市"] == (1, 0)
    assert coverage([("26100", "26101", "紫野", "1-イ", True)],
                    [("26102", "紫野", "1-イ", ARB)])["京都市"] == (0, 0)
    for lot in ("1-イ内", "1-ハ", "1-イ-2", "イ1"):
        assert coverage([("13215", "13215", "谷保", lot, True)],
                        [("13215", "谷保", lot, ARB)])["国立市"] == (1, 0)
