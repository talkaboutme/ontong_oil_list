import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_stations as bs  # noqa: E402
import opinet  # noqa: E402

X, Y = opinet.to_katec(127.3500, 36.3000)


def test_road_key_ignores_spaces_metro_suffix_and_parentheses():
    a = bs.addr_key("대전 서구 도산로213 ")
    b = bs.addr_key("대전광역시 서구 도산로 213 (가수원동)")
    assert a == b == ("road", "서구", "도산로", "213")


def test_road_key_with_beongil():
    assert bs.addr_key("대전 대덕구 대화로50번길90") == bs.addr_key("대전광역시 대덕구 대화로50번길 90")
    assert bs.addr_key("대전 대덕구 대화로50번길90") != bs.addr_key("대전광역시 대덕구 대화로 90")


def test_jibun_key_drops_beonji_tail():
    a = bs.addr_key("대전 중구 중촌동198-1번지 198-2")
    b = bs.addr_key("대전광역시 중구 중촌동 198-1")
    assert a == b == ("jibun", "중구", "중촌동", "198-1")


def test_phone_key():
    assert bs.phone_key("042-222-2700") == "0422222700"
    assert bs.phone_key("042-0000-0000") is None
    assert bs.phone_key(None) is None


def detail(uid, road=None, jibun=None, phone=None, name="주유소"):
    return {"uni_id": uid, "name": name, "brand": "SKE", "road_addr": road, "jibun_addr": jibun,
            "phone": phone, "x": X, "y": Y}


DETAILS = {
    "R1": detail("R1", road="대전광역시 서구 도산로 213 (가수원동)", jibun="대전광역시 서구 가수원동 1"),
    "J1": detail("J1", road="대전광역시 중구 중촌로 1", jibun="대전광역시 중구 중촌동 198-1"),
    "P1": detail("P1", road="대전광역시 동구 다른로 9", phone="042-626-6626"),
    "N1": detail("N1", road="대전광역시 유성구 엉뚱로 5", name="(주)학하 학하셀프주유소"),
    "S2": detail("S2", road="대전광역시 서구 계룡로 500", name="SK네트웍스(주)"),
}


def partner(name, address, phone=None, cashback=True):
    return {"name": name, "address": address, "phone": phone, "cashback": cashback}


def test_match_priority_road_then_jibun_then_phone_then_name():
    idx = bs.Index(DETAILS)
    assert idx.match(partner("가", "대전 서구 도산로213 ")) == ("R1", "road")
    assert idx.match(partner("나", "대전 중구 중촌동198-1번지 198-2")) == ("J1", "jibun")
    assert idx.match(partner("다", "대전 동구 없는로1", "042-626-6626")) == ("P1", "phone")
    assert idx.match(partner("(주)학하 학하셀프주유소", "대전 유성구 엉뚱로7")) == ("N1", "name")  # 같은 길, 번호만 다름


def test_same_name_different_branch_is_not_matched_by_name_alone():
    idx = bs.Index(DETAILS)
    # 'SK네트웍스(주)'는 여러 지점이 같은 상호 → 다른 길이면 상호만으로 매칭하지 않는다
    assert idx.match(partner("SK네트웍스(주)", "대전 서구 대덕대로188")) == (None, None)


def test_build_outputs_only_cashback_with_prices_and_meta():
    partners = [
        partner("가", "대전 서구 도산로213 ", "042-0000-0000"),
        partner("미제공", "대전 중구 중촌동198-1번지 198-2", cashback=False),
        partner("좌표만", "대전 유성구 구암동505-1"),
        partner("못찾음", "대전 유성구 없는동1"),
    ]
    stations = {"R1": {"uni_id": "R1", "prices": {"gasoline": 1650, "diesel": None, "premium": None, "lpg": None}}}

    def geocode(addr):
        return (36.36, 127.33) if "구암동" in addr else None

    out = bs.build(partners, stations, DETAILS, geocode, rate=13,
                   prices_at="2026-12-01T18:00:00+09:00", scanned_at="2026-12-01T17:57:02+09:00")
    names = [s["name"] for s in out["stations"]]
    assert names == ["가", "좌표만"]
    first = out["stations"][0]
    assert first["prices"] == {"gasoline": 1650, "diesel": None, "premium": None, "lpg": None}
    assert first["phone"] is None  # 자리표시 번호는 없음 처리 (오피넷에도 없음)
    assert abs(first["lat"] - 36.30) < 1e-4 and abs(first["lng"] - 127.35) < 1e-4
    assert out["stations"][1]["prices"] == {"gasoline": None, "diesel": None, "premium": None, "lpg": None}
    assert out["stations"][1]["match"] == "geocode"
    assert out["meta"]["cashback_rate"] == 13
    assert out["meta"]["prices_at"] == "2026-12-01T18:00:00+09:00"
    assert out["meta"]["partners_scanned_at"] == "2026-12-01T17:57:02+09:00"
    assert [u["name"] for u in out["report"]["dropped"]] == ["못찾음"]


def test_phone_falls_back_to_opinet():
    out = bs.build([partner("다", "대전 동구 없는로1", None)], {}, {**DETAILS, "P1": detail("P1", road="대전광역시 동구 없는로 1", phone="042-626-6626")},
                   lambda a: None, rate=13, prices_at="t", scanned_at="s")
    assert out["stations"][0]["phone"] == "042-626-6626"


def test_merge_last_keeps_previous_prices_for_missing_stations():
    now = {"A": {"uni_id": "A", "prices": {"gasoline": 1600, "diesel": None, "premium": None, "lpg": None}}}
    last = {"A": {"gasoline": 1590, "diesel": 1500, "premium": None, "lpg": None}, "B": {"gasoline": 1700, "diesel": 1600, "premium": None, "lpg": None}}
    merged = bs.merge_last(now, last)
    assert merged["A"]["prices"]["gasoline"] == 1600          # 이번 값 우선
    assert merged["A"]["prices"]["diesel"] == 1500            # 이번에 빠진 값은 직전 값
    assert merged["B"]["prices"]["gasoline"] == 1700          # 이번에 못 받은 주유소도 유지


def test_price_targets_are_matched_cashback_positions_and_lpg_sellers():
    details = {
        "A": {"uni_id": "A", "name": "가", "road_addr": "대전 서구 도산로 213", "x": 1.0, "y": 2.0, "lpg_yn": "N"},
        "B": {"uni_id": "B", "name": "나", "road_addr": "대전 중구 계룡로 10", "x": 3.0, "y": 4.0, "lpg_yn": "Y"},
        "C": {"uni_id": "C", "name": "다", "road_addr": "대전 동구 대전로 5", "x": 5.0, "y": 6.0, "lpg_yn": "C"},
    }
    partners = [
        {"name": "가", "address": "대전 서구 도산로213", "cashback": True},
        {"name": "나", "address": "대전 중구 계룡로10", "cashback": True},
        {"name": "다", "address": "대전 동구 대전로5", "cashback": False},
        {"name": "라", "address": "대전 유성구 없는로1", "cashback": True},
    ]
    pts, lpg = bs.price_targets(partners, details)
    assert sorted(pts) == [(1.0, 2.0), (3.0, 4.0)]
    assert lpg == [(3.0, 4.0)]


def test_partners_registered_twice_for_one_station_become_one_pin():
    details = {"R1": detail("R1", road="대전광역시 서구 도산로 213", name="가수원셀프주유소")}
    partners = [
        partner("(주)갑에너지", "대전 서구 도산로213"),
        partner("가수원주유소", "대전 서구 도산로 213"),
        partner("좌표만", "대전 유성구 구암동505-1"),
        partner("좌표만(주)", "대전 유성구 구암동 505-1"),
    ]
    out = bs.build(partners, {}, details, lambda a: (36.36, 127.33), rate=13, prices_at="t", scanned_at="s")
    assert [s["name"] for s in out["stations"]] == ["가수원셀프주유소", "좌표만"]
    assert out["report"]["merged"] == 2


def test_prices_fresh_skips_refetch_within_window():
    assert bs.prices_fresh("2026-12-02T09:00:00+09:00", "2026-12-02T10:30:00+09:00", 120) is True
    assert bs.prices_fresh("2026-12-02T09:00:00+09:00", "2026-12-02T11:30:00+09:00", 120) is False
    assert bs.prices_fresh(None, "2026-12-02T10:30:00+09:00", 120) is False
    assert bs.prices_fresh("2026-12-02T09:00:00+09:00", "2026-12-02T09:10:00+09:00", 0) is False
