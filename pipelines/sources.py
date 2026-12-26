"""配布ファイルに対して確認した自治体・国土交通省の出典情報。"""

from dataclasses import dataclass
from datetime import date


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
    layer_name: str | None
    source_epsg: int
    town_field: str
    chiban_field: str
    town_code_field: str | None = None
    small_area_field: str | None = None
    city_code_field: str | None = None
    ward_codes: tuple[str, ...] = ()
    license_id: str = "CC-BY-4.0"
    license_url: str = "https://creativecommons.org/licenses/by/4.0/deed.ja"
    distribution_page_url: str | None = None
    distribution_terms_url: str | None = None
    terms_asset_sha256: str | None = None
    published_rows: int | None = None
    """配布が終わった原典の画地数。指定すると、配布ファイルの代わりに公開中の表から引き継ぐ。"""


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
        published_rows=12594,
    ),
)

MLIT_PAGE = "https://www.mlit.go.jp/tochi_fudousan_kensetsugyo/tochi_fudousan_kensetsugyo_tk17_000001_00063.html"
MLIT_TERMS = "https://www.mlit.go.jp/link.html"
PDL = "https://www.digital.go.jp/resources/open_data/public_data_license_v1.0"
CC_BY_21_JP = "https://creativecommons.org/licenses/by/2.1/jp/"
KYOTO_TERMS = "f8d5244b788f417885adc1caf505dd8606b77640aa41d6fab14c13f6d3258a4e"


def mlit_source(
    city_code, municipality_name, title, page_url, terms_url, source_epsg, sha256,
    *, archive_name=None, **details,
):
    return Source(
        city_code=city_code,
        municipality_name=municipality_name,
        title=title,
        page_url=page_url,
        download_url=(
            "https://www.mlit.go.jp/tochi_fudousan_kensetsugyo/content/"
            + (archive_name or f"{city_code}_Shapefile.zip")
        ),
        terms_url=terms_url,
        reference_date=None,
        sha256=sha256,
        layer_name=None,
        source_epsg=source_epsg,
        town_field="大字名",
        small_area_field="小字名",
        chiban_field="地番",
        city_code_field="行政区域C",
        distribution_page_url=MLIT_PAGE,
        distribution_terms_url=MLIT_TERMS,
        **details,
    )


SOURCES += (
    mlit_source(
        "01395", "ニセコ町", "ニセコ町 地番図（GIS用データ）",
        "https://www.town.niseko.lg.jp/chosei/opendata/",
        "https://www.town.niseko.lg.jp/resources/output/contents/file/release/2424/26814/Niseko_Town_Open_Data_Terms_of_Use_20190716.pdf",
        6679, "8460864eb5256592c415321b63526f485ffeeb59712d555d51ffbb58e5cf4c86",
        archive_name="001973780.zip",
    ),
    mlit_source(
        "11222", "越谷市", "越谷市財務部資産税課 地番図データ",
        "https://opendata.pref.saitama.lg.jp/resources/7269",
        "https://www.city.koshigaya.saitama.jp/kurashi_shisei/kurashi/zeikin/koteisisan_tosikeikaku/tibanzu_opendate.html",
        6677, "30fbbbbdc4971cc86a1d078ab548e7b82f9c8af0340d543fcde6e8c1b3a3802c",
        license_id="JP-PDL-1.0", license_url=PDL,
    ),
    mlit_source(
        "22211", "磐田市", "磐田市 地番図オープンデータ",
        "https://www.city.iwata.shizuoka.jp/shiseijouhou/1006207/1002775.html",
        "https://www.city.iwata.shizuoka.jp/_res/projects/default_project/_page_/001/002/775/kiyaku.pdf",
        6676, "fd08f0425be5616ff9f3753a62ab291a0ff9df8ae8dc15c50cc266ee0a67da6a",
        license_id="CC-BY-2.1-JP", license_url=CC_BY_21_JP,
    ),
    mlit_source(
        "23100", "名古屋市", "名古屋市 地番参考図",
        "https://data.bodik.jp/dataset/231002_0703030000_chibansankouzu",
        "https://data.bodik.jp/dataset/231002_0703030000_chibansankouzu",
        6675, "27a92804daf0e770b06a84c9cb4bb431842075805d6b502a35ee12bf23e7d4b2",
        ward_codes=tuple(str(code) for code in range(23101, 23117)),
    ),
    mlit_source(
        "26100", "京都市", "京都市固定資産税（土地）地番図データ",
        "https://data.city.kyoto.lg.jp/dataset/00677/",
        "https://data.city.kyoto.lg.jp/resource/?id=20502",
        6674, "fe5784b439f63cf8f1ee4f632a34cf169cd0ee831d3c6a016b0cf508aa88ba50",
        ward_codes=tuple(str(code) for code in range(26101, 26112)),
        terms_asset_sha256=KYOTO_TERMS,
    ),
    mlit_source(
        "26209", "長岡京市", "長岡京市 地番参考図",
        "https://www.city.nagaokakyo.lg.jp/0000012991.html",
        "https://www.city.nagaokakyo.lg.jp/cmsfiles/contents/0000010/10652/riyoukiyaku.pdf",
        6674, "b1701f4bfe703884c40b456d1611083d5bf63f95498e724b3ec56f605d650ea0",
    ),
    mlit_source(
        "27228", "泉南市", "泉南市 地番現況図",
        "https://www.city.sennan.lg.jp/kurashi/zeikin/kotei/1505179638432.html",
        "https://www.city.sennan.lg.jp/material/files/group/9/riyokiyaku.pdf",
        6674, "43da8e4486fc109787c428925cac89e120b46d4eaa11f57b0f82c2bb9ed04409",
    ),
    mlit_source(
        "28210", "加古川市", "加古川市 地番参考図（土地家屋図）",
        "https://opendata-api-kakogawa.jp/ckan/dataset/landhouse",
        "https://opendata-api-kakogawa.jp/ckan/dataset/23514c57-f4ff-489f-82e7-332dbcf97e76/resource/9f52ea96-6e7f-4ad5-8eb2-b9c6313dcb2d/download/.pdf",
        6673, "fcf7930a5f5729ae0a5bc008e20e9e4e5856beffeb7d8475dfde3d36b4c72f92",
    ),
    mlit_source(
        "29201", "奈良市", "奈良市地番参考図の地図データ（シェープ形式）",
        "https://www.city.nara.lg.jp/soshiki/14/104605.html",
        "https://www.city.nara.lg.jp/uploaded/attachment/169004.pdf",
        6674, "5cc979ebfd33b75b8d85cff7484942f2c8d6e1591b068805d8c736bf912a4435",
        license_id="CC-BY-2.1-JP", license_url=CC_BY_21_JP,
    ),
    mlit_source(
        "34207", "福山市", "福山市地番図データ",
        "https://data.city.fukuyama.hiroshima.jp/dataset/digital_numbers_map",
        "https://data.city.fukuyama.hiroshima.jp/terms",
        6671, "856934afd7c7b1a1be92126643cde71880d9147adb439bb29e01ecd0b8d38797",
        license_id="FUKUYAMA-CC-BY", license_url="https://opendefinition.org/licenses/cc-by/",
    ),
)
