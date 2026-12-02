import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))

import opinet  # noqa: E402

ROW = {"UNI_ID": "A0001", "POLL_DIV_CD": "SKE", "OS_NM": "가수원주유소", "PRICE": 1650,
       "GIS_X_COOR": 233000.0, "GIS_Y_COOR": 412000.0}
EMPTY = {"RESULT": {"OIL": []}}


def around(*rows):
    return {"RESULT": {"OIL": list(rows)}}


def test_cover_centers_covers_every_point_with_few_centers():
    pts = [(0, 0), (1000, 0), (0, 1500), (20000, 0), (21000, 500)]
    centers = opinet.cover_centers(pts, radius=4800)
    assert len(centers) == 2
    assert all(min(((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 for cx, cy in centers) <= 4800 for x, y in pts)
    assert opinet.cover_centers([], radius=4800) == []


def test_budget_counts_per_day_and_resets_next_day():
    state = {"day": "2026-12-01", "calls": 279}
    b = opinet.Budget(state, today="2026-12-01", cap=280)
    assert b.left() == 1 and b.take() is True and b.take() is False
    assert state["calls"] == 280
    b2 = opinet.Budget(state, today="2026-12-02", cap=280)
    assert b2.left() == 280 and state == {"day": "2026-12-02", "calls": 0}


def test_fetch_prices_reads_each_product_at_its_centers():
    calls = []

    def fetch(api, params):
        calls.append((params["x"], params["prodcd"]))
        price = {"B027": 1650, "D047": 1550, "B034": 1900, "K015": 1050}[params["prodcd"]]
        return around(dict(ROW, PRICE=price))

    b = opinet.Budget({}, today="2026-12-02", cap=280)
    stations, ok = opinet.fetch_prices(fetch, centers=[(1, 1), (2, 2)], lpg_centers=[(3, 3)], budget=b)
    assert ok is True
    assert sorted(calls) == [(1, "B027"), (1, "B034"), (1, "D047"), (2, "B027"), (2, "B034"), (2, "D047"), (3, "K015")]
    assert stations["A0001"]["prices"] == {"gasoline": 1650, "diesel": 1550, "premium": 1900, "lpg": 1050}
    assert b.state["calls"] == 7


def test_fetch_prices_stops_at_first_empty_answer_because_quota_is_spent():
    calls = []

    def fetch(api, params):
        calls.append(params["prodcd"])
        return EMPTY

    stations, ok = opinet.fetch_prices(fetch, centers=[(1, 1), (2, 2)], lpg_centers=[], budget=opinet.Budget({}, "d", 280))
    assert ok is False and stations == {} and len(calls) == 1


def test_fetch_prices_stops_when_budget_runs_out():
    b = opinet.Budget({"day": "d", "calls": 279}, "d", 280)
    stations, ok = opinet.fetch_prices(lambda a, p: around(ROW), centers=[(1, 1)], lpg_centers=[], budget=b)
    assert ok is False and "A0001" in stations and b.left() == 0


def test_discover_resumes_and_trusts_zero_only_when_a_later_call_answers():
    grid = [(0, 0), (1, 1), (2, 2)]
    answers = {(0, "B027"): around(ROW), (0, "K015"): EMPTY,          # 0번 K015: 뒤 호출이 응답하므로 진짜 0건
               (1, "B027"): EMPTY, (1, "K015"): around(dict(ROW, UNI_ID="A0002")),
               (2, "B027"): EMPTY, (2, "K015"): EMPTY}               # 마지막 두 0건은 한도 소진일 수 있음
    detail = {"RESULT": {"OIL": [{"UNI_ID": "A0002", "OS_NM": "새주유소", "NEW_ADR": "대전 동구 우암로 365",
                                  "VAN_ADR": "", "TEL": "042-1", "GIS_X_COOR": 1, "GIS_Y_COOR": 2,
                                  "LPG_YN": "Y", "OIL_PRICE": []}]}}

    asked = set()

    def fetch(api, params):
        if api == "detailById.do":
            return detail
        k = (params["x"], params["prodcd"])
        if k in asked:   # 확인 호출(0번 B027 재질문)에도 0건 — 반경검색이 한도에 걸린 상황
            return EMPTY
        asked.add(k)
        return answers[k]

    disc = {}
    details = opinet.discover(fetch, {"A0001": {"uni_id": "A0001"}}, disc, opinet.Budget({}, "d", 280),
                              grid=grid, reserve=0, now="2026-12-02T04:07:00+09:00")
    assert sorted(disc["done"]) == ["0:B027", "0:K015", "1:B027", "1:K015"]
    assert disc.get("completed_at") is None
    assert details["A0002"]["road_addr"] == "대전 동구 우암로 365"
    assert disc["pending"] == []

    details = opinet.discover(lambda a, p: around(ROW), details, disc, opinet.Budget({}, "d", 280),
                              grid=grid, reserve=0, now="2026-12-02T04:07:00+09:00")
    assert disc["completed_at"] == "2026-12-02T04:07:00+09:00"


def test_discover_keeps_reserve_and_remembers_unfetched_details():
    b = opinet.Budget({"day": "d", "calls": 270}, "d", 280)
    disc = {}
    opinet.discover(lambda a, p: around(dict(ROW, UNI_ID="A0009")) if a == "aroundAll.do" else EMPTY,
                    {}, disc, b, grid=[(0, 0)] * 10, reserve=8, now="t")
    assert b.state["calls"] == 272          # 280 - 8 남기고 멈춤
    assert disc["pending"] == ["A0009"]     # 상세는 다음 회차에


def test_discover_restarts_thirty_days_after_completion():
    disc = {"done": ["0:B027", "0:K015"], "completed_at": "2026-10-01T04:07:00+09:00", "pending": []}
    calls = []
    opinet.discover(lambda a, p: calls.append(1) or around(ROW), {"A0001": {}}, disc,
                    opinet.Budget({}, "d", 280), grid=[(0, 0)], reserve=0, now="2026-12-02T04:07:00+09:00")
    assert len(calls) == 2 and disc["completed_at"] == "2026-12-02T04:07:00+09:00"
    calls.clear()
    opinet.discover(lambda a, p: calls.append(1) or around(ROW), {"A0001": {}}, disc,
                    opinet.Budget({}, "d", 280), grid=[(0, 0)], reserve=0, now="2026-12-03T04:07:00+09:00")
    assert calls == []


def test_discover_confirms_trailing_zero_points_with_one_known_good_call():
    calls = []

    def fetch(api, params):
        calls.append((params["x"], params["prodcd"]))
        return around(ROW) if params["x"] == 0 else EMPTY   # 1번 격자는 산이라 진짜 0건

    disc = {}
    opinet.discover(fetch, {"A0001": {}}, disc, opinet.Budget({}, "d", 280), grid=[(0, 0), (1, 1)],
                    reserve=0, now="2026-12-02T04:07:00+09:00")
    assert disc["completed_at"] == "2026-12-02T04:07:00+09:00"
    assert calls[-1] == (0, "B027") and len(calls) == 5


def test_fetch_prices_adds_premium_last_and_an_empty_premium_answer_is_not_quota():
    calls = []

    def fetch(api, params):
        calls.append((params["x"], params["prodcd"]))
        if params["prodcd"] == "B034":
            return EMPTY if params["x"] == 1 else around(dict(ROW, PRICE=2050))  # 1번 자리 근처엔 고급유 파는 곳 없음
        return around(dict(ROW, PRICE=1650))

    stations, ok = opinet.fetch_prices(fetch, centers=[(1, 1), (2, 2)], lpg_centers=[], budget=opinet.Budget({}, "d", 280))
    assert ok is True
    assert [p for _, p in calls] == ["B027", "D047", "B027", "D047", "B034", "B034"]
    assert stations["A0001"]["prices"]["premium"] == 2050
