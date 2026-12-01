import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import opinet  # noqa: E402


def test_katec_example_is_gangnam():
    lng, lat = opinet.to_wgs84(314681.8, 544837)  # 오피넷 문서의 예시 좌표
    assert abs(lng - 127.03) < 0.01 and abs(lat - 37.50) < 0.01


def test_roundtrip():
    x, y = opinet.to_katec(127.3845, 36.3504)  # 대전시청
    lng, lat = opinet.to_wgs84(x, y)
    assert abs(lng - 127.3845) < 1e-6 and abs(lat - 36.3504) < 1e-6


def test_grid_covers_daejeon_within_radius():
    grid = opinet.daejeon_grid()
    worst = 0.0
    for i in range(31):
        for j in range(31):
            lat = 36.18 + (36.50 - 36.18) * i / 30
            lng = 127.25 + (127.56 - 127.25) * j / 30
            x, y = opinet.to_katec(lng, lat)
            worst = max(worst, min(math.hypot(x - gx, y - gy) for gx, gy in grid))
    assert worst <= 5000, worst
    assert len(grid) <= 60


AROUND = {"RESULT": {"OIL": [
    {"UNI_ID": "A0001", "POLL_DIV_CO": "SKE", "OS_NM": "가 주유소", "PRICE": "1650", "DISTANCE": 120.5,
     "GIS_X_COOR": 344951.2, "GIS_Y_COOR": 416812.3},
    {"UNI_ID": "A0002", "POLL_DIV_CD": "GSC", "OS_NM": "나 주유소", "PRICE": 1702, "DISTANCE": "900",
     "GIS_X_COOR": "345000", "GIS_Y_COOR": "417000"},
]}}


def test_parse_around_reads_both_brand_fields_and_int_prices():
    rows = opinet.parse_around(AROUND, "B027")
    assert [r["uni_id"] for r in rows] == ["A0001", "A0002"]
    assert [r["brand"] for r in rows] == ["SKE", "GSC"]
    assert [r["price"] for r in rows] == [1650, 1702]
    assert rows[1]["x"] == 345000.0


def test_parse_around_empty():
    assert opinet.parse_around({"RESULT": {"OIL": []}}, "B027") == []
    assert opinet.parse_around({}, "B027") == []


DETAIL = {"RESULT": {"OIL": [{
    "UNI_ID": "A0001", "POLL_DIV_CO": "SKE", "OS_NM": "가 주유소",
    "VAN_ADR": "대전광역시 서구 가수원동 100-1", "NEW_ADR": "대전광역시 서구 도산로 213 (가수원동)",
    "TEL": "042-111-2222", "LPG_YN": "N", "GIS_X_COOR": "344951.2", "GIS_Y_COOR": "416812.3",
    "OIL_PRICE": [
        {"PRODCD": "B027", "PRICE": "1650", "TRADE_DT": "20261201", "TRADE_TM": "093000"},
        {"PRODCD": "D047", "PRICE": 1550, "TRADE_DT": "20261201", "TRADE_TM": "093000"},
        {"PRODCD": "B034", "PRICE": 1900, "TRADE_DT": "20261201", "TRADE_TM": "093000"},
    ],
}]}}


def test_parse_detail():
    d = opinet.parse_detail(DETAIL)
    assert d["uni_id"] == "A0001"
    assert d["road_addr"] == "대전광역시 서구 도산로 213 (가수원동)"
    assert d["jibun_addr"] == "대전광역시 서구 가수원동 100-1"
    assert d["phone"] == "042-111-2222"
    assert d["prices"] == {"gasoline": 1650, "diesel": 1550, "lpg": None}
    assert d["lpg_yn"] == "N"


def test_collect_merges_products_and_fetches_unknown_details_once():
    calls = []

    def fake_fetch(api, params):
        calls.append((api, params.get("prodcd") or params.get("id")))
        if api == "aroundAll.do":
            if params["prodcd"] == "B027":
                return AROUND
            if params["prodcd"] == "D047":
                return {"RESULT": {"OIL": [dict(AROUND["RESULT"]["OIL"][0], PRICE=1550)]}}
            return {"RESULT": {"OIL": []}}
        return DETAIL if params["id"] == "A0001" else {"RESULT": {"OIL": [dict(DETAIL["RESULT"]["OIL"][0], UNI_ID="A0002")]}}

    stations, details = opinet.collect(fake_fetch, details={"A0002": {"uni_id": "A0002"}}, grid=[(0, 0), (1, 1)])
    assert stations["A0001"]["prices"] == {"gasoline": 1650, "diesel": 1550, "lpg": None}
    assert stations["A0002"]["prices"]["gasoline"] == 1702
    assert [c for c in calls if c[0] == "detailById.do"] == [("detailById.do", "A0001")]  # A0002는 캐시에 있음
    assert "A0001" in details


def test_collect_skips_failed_grid_points():
    def flaky(api, params):
        if api == "aroundAll.do" and params["x"] == 0:
            raise OSError("timeout")
        if api == "aroundAll.do":
            return AROUND if params["prodcd"] == "B027" else {"RESULT": {"OIL": []}}
        return DETAIL

    stations, _ = opinet.collect(flaky, details={}, grid=[(0, 0), (1, 1)])
    assert "A0001" in stations
