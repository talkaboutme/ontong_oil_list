import copy
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import parse_scan  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "scan_sample.json"


def load():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def by_name(stations, name):
    hits = [s for s in stations if s["name"] == name]
    assert len(hits) == 1, f"{name}: {len(hits)} hits"
    return hits[0]


def test_badge_and_fields():
    items = parse_scan.extract_items(load()["pages"][0])
    s = by_name(items, "(자)유한가스")
    assert s["cashback"] is True
    assert s["phone"] == "042-222-2700"
    assert s["address"] == "대전 중구 중촌동198-1번지 198-2"


def test_placeholder_phone_is_none():
    items = parse_scan.extract_items(load()["pages"][0])
    s = by_name(items, "(유)용명에너지 신대전셀프주유소")
    assert s["phone"] is None
    assert s["cashback"] is False


def test_tag_chip_not_badge():
    stations = parse_scan.parse_scan(load())
    assert by_name(stations, "(주) 차세대주유소")["cashback"] is None


def test_split_across_pages_merged():
    stations = parse_scan.parse_scan(load())
    s = by_name(stations, "(주) 대성바이오")
    assert s["address"] == "대전 대덕구 한밭대로1180"
    assert s["cashback"] is True


def test_multiline_badge():
    stations = parse_scan.parse_scan(load())
    assert by_name(stations, "(주)가수원주유소")["cashback"] is True


def test_dedupe_keeps_order():
    names = [s["name"] for s in parse_scan.parse_scan(load())]
    assert names == [
        "(유)용명에너지 신대전셀프주유소",
        "(자)유한가스",
        "(주) 뉴월드에너지",
        "(주) 대성바이오",
        "(주) 차세대주유소",
        "(주)가수원주유소",
    ]


def test_page_without_stations_ignored():
    scan = load()
    with_popup = copy.deepcopy(scan)
    with_popup["pages"].append({"index": 2, "nodes": [
        {"i": 0, "p": -1, "d": 0, "cls": "android.widget.FrameLayout", "text": None, "desc": None,
         "vid": None, "b": [0, 0, 1080, 2400], "clk": False, "scr": False},
        {"i": 1, "p": 0, "d": 1, "cls": "android.widget.Button", "text": "오늘하루보지않기", "desc": None,
         "vid": None, "b": [50, 1760, 540, 1900], "clk": True, "scr": False},
    ]})
    assert parse_scan.parse_scan(with_popup) == parse_scan.parse_scan(scan)


def test_build_partners_schema():
    out = parse_scan.build_partners(load(), "data/raw/scan-20261201-163000.json")
    assert out["schema"] == 1
    assert out["count"] == 6
    assert out["source"] == "data/raw/scan-20261201-163000.json"
    assert out["scanned_at"] == "2026-12-01T16:32:10+09:00"
    assert set(out["stations"][0]) == {"name", "phone", "address", "cashback"}


# ---- 실제 온통대전 화면에서 수집한 3쪽 (2026-12-01). 캐시백 표시는 그림이라 글자가 없고 색(rgb)으로만 구분된다.
REAL = ROOT / "tests" / "fixtures" / "scan_real_3pages.json"


def load_real():
    return json.loads(REAL.read_text(encoding="utf-8"))


def test_real_scan_ten_stations_in_order():
    names = [s["name"] for s in parse_scan.parse_scan(load_real())]
    assert names == [
        "(유)용명에너지 신대전셀프주유소", "(자)유한가스", "(주) 뉴월드에너지", "(주) 대성바이오",
        "(주) 차세대주유소", "(주)가수원주유소", "(주)갑천에너지갑천주유소", "(주)구암상사주유소",
        "(주)김여사네 대전지점", "(주)남강 중앙로셀프주유소",
    ]


def test_real_scan_cashback_from_badge_color():
    st = parse_scan.parse_scan(load_real())
    assert by_name(st, "(유)용명에너지 신대전셀프주유소")["cashback"] is False
    assert by_name(st, "(자)유한가스")["cashback"] is True
    assert by_name(st, "(주) 뉴월드에너지")["cashback"] is False
    assert by_name(st, "(주) 대성바이오")["cashback"] is True
    assert by_name(st, "(주) 차세대주유소")["cashback"] is True
    assert by_name(st, "(주)갑천에너지갑천주유소")["cashback"] is None  # 색 정보 없음 → 확인 필요


def test_real_address_trailing_space_stripped():
    st = parse_scan.parse_scan(load_real())
    assert by_name(st, "(유)용명에너지 신대전셀프주유소")["address"] == "대전 서구 도산로213"


def test_classify_badge_color():
    assert parse_scan.classify_badge_color("#5b9da3") is True    # 청록 = 캐시백 제공
    assert parse_scan.classify_badge_color("#939393") is False   # 회색 = 미제공
    assert parse_scan.classify_badge_color("#b08080") is None    # 다른 색 = 확인 필요
    assert parse_scan.classify_badge_color(None) is None


def test_classify_real_teal_from_device_screenshot():
    # 0.2.0 앱이 실제 기기 캡처에서 잰 색 (2026-12-01 수집: 청록 130개, 회색 274개)
    assert parse_scan.classify_badge_color("#3fa1a7") is True
