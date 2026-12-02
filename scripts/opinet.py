"""오피넷(한국석유공사) Open API로 대전 주유소의 좌표·가격·주소를 모은다.

- aroundAll.do: 기준점(KATEC) 반경 5000m 이내 주유소와 제품별 가격
- detailById.do: 주유소 주소(도로명·지번)·전화 (처음 보는 주유소만 호출해 캐시)
- 무료키는 일반 API 하루 300건 → Budget으로 하루 호출 수를 지킨다
"""
import json
import math
import time
import urllib.parse
import urllib.request
from datetime import datetime

from pyproj import Transformer

BASE = "https://www.opinet.co.kr/api/"
KATEC = ("+proj=tmerc +lat_0=38 +lon_0=128 +k=0.9999 +x_0=400000 +y_0=600000 +ellps=bessel "
         "+units=m +no_defs +towgs84=-115.80,474.99,674.11,1.16,-2.31,-1.63,6.43")
PRODUCTS = {"B027": "gasoline", "D047": "diesel", "B034": "premium", "K015": "lpg"}
OPTIONAL = {"B034"}  # 파는 곳이 드물어 0건이 정상일 수 있는 제품 (한도 소진 판단에서 뺀다)
RADIUS = 5000
DAEJEON_BBOX = (36.18, 127.25, 36.50, 127.56)  # 남, 서, 북, 동

_to_katec = Transformer.from_crs("EPSG:4326", KATEC, always_xy=True)
_to_wgs = Transformer.from_crs(KATEC, "EPSG:4326", always_xy=True)


def to_katec(lng, lat):
    return _to_katec.transform(lng, lat)


def to_wgs84(x, y):
    return _to_wgs.transform(x, y)


def daejeon_grid(spacing_m=6500):
    """대전 경계 상자를 반경 5000m 원으로 빈틈없이 덮는 격자 (간격 ≤ 5000·√2)."""
    s, w, n, e = DAEJEON_BBOX
    xs = [to_katec(lng, lat)[0] for lat in (s, n) for lng in (w, e)]
    ys = [to_katec(lng, lat)[1] for lat in (s, n) for lng in (w, e)]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    nx = max(1, math.ceil((x1 - x0) / spacing_m))
    ny = max(1, math.ceil((y1 - y0) / spacing_m))
    dx, dy = (x1 - x0) / nx, (y1 - y0) / ny
    return [(x0 + dx * (i + 0.5), y0 + dy * (j + 0.5)) for i in range(nx) for j in range(ny)]


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _price(v):
    f = _num(v)
    return int(round(f)) if f and f > 0 else None


def _oils(resp):
    oil = ((resp or {}).get("RESULT") or {}).get("OIL") or []
    return oil if isinstance(oil, list) else [oil]


def _brand(row):
    return row.get("POLL_DIV_CD") or row.get("POLL_DIV_CO")


def parse_around(resp, prodcd):
    return [{
        "uni_id": r.get("UNI_ID"),
        "name": (r.get("OS_NM") or "").strip(),
        "brand": _brand(r),
        "x": _num(r.get("GIS_X_COOR")),
        "y": _num(r.get("GIS_Y_COOR")),
        "price": _price(r.get("PRICE")),
        "prodcd": prodcd,
    } for r in _oils(resp) if r.get("UNI_ID")]


def parse_detail(resp):
    rows = _oils(resp)
    if not rows:
        return None
    r = rows[0]
    prices = {v: None for v in PRODUCTS.values()}
    op = r.get("OIL_PRICE") or []
    for p in (op if isinstance(op, list) else [op]):
        key = PRODUCTS.get(p.get("PRODCD"))
        if key:
            prices[key] = _price(p.get("PRICE"))
    return {
        "uni_id": r.get("UNI_ID"),
        "name": (r.get("OS_NM") or "").strip(),
        "brand": _brand(r),
        "road_addr": (r.get("NEW_ADR") or "").strip() or None,
        "jibun_addr": (r.get("VAN_ADR") or "").strip() or None,
        "phone": (r.get("TEL") or "").strip() or None,
        "x": _num(r.get("GIS_X_COOR")),
        "y": _num(r.get("GIS_Y_COOR")),
        "prices": prices,
        "lpg_yn": r.get("LPG_YN"),
    }


def make_fetch(key, retries=3, pause=1.0):
    """실제 HTTP 호출. 키는 로그에 남기지 않는다."""
    def fetch(api, params):
        q = dict(params, out="json", certkey=key)
        url = BASE + api + "?" + urllib.parse.urlencode(q)
        last = None
        for attempt in range(retries):
            try:
                with urllib.request.urlopen(url, timeout=30) as r:
                    return json.loads(r.read().decode("utf-8"))
            except Exception as e:  # noqa: BLE001 - 네트워크·JSON 오류 모두 재시도
                last = e
                time.sleep(pause * (attempt + 1))
        raise OSError(f"{api} 실패: {type(last).__name__}")
    return fetch


DAILY_CAP = 280         # 무료키 일반 API 하루 300건 — 진단·재시도 여유 20건
REDISCOVER_DAYS = 30    # 전체 탐색을 마친 뒤 새 주유소를 다시 찾는 주기
DISCOVER_PRODUCTS = ("B027", "K015")  # 휘발유 파는 곳 + LPG 충전소


class Budget:
    """하루(KST 날짜) 호출 수를 state에 적어 두고 상한을 넘지 않게 한다."""

    def __init__(self, state, today, cap=DAILY_CAP):
        if state.get("day") != today:
            state["day"], state["calls"] = today, 0
        self.state, self.cap = state, cap

    def left(self):
        return max(0, self.cap - self.state.get("calls", 0))

    def take(self):
        if self.left() <= 0:
            return False
        self.state["calls"] = self.state.get("calls", 0) + 1
        return True


def cover_centers(points, radius=4800):
    """모든 점이 어느 중심에서 radius 안에 들도록 점들 가운데 중심을 고른다 (탐욕법)."""
    left, centers = list(points), []
    while left:
        best = max(left, key=lambda c: sum(1 for p in left if math.dist(c, p) <= radius))
        centers.append(best)
        left = [p for p in left if math.dist(best, p) > radius]
    return centers


def _add(stations, rows):
    for row in rows:
        st = stations.setdefault(row["uni_id"], {
            "uni_id": row["uni_id"], "name": row["name"], "brand": row["brand"],
            "x": row["x"], "y": row["y"], "prices": {v: None for v in PRODUCTS.values()},
        })
        if row["price"] is not None:
            st["prices"][PRODUCTS[row["prodcd"]]] = row["price"]


def fetch_prices(fetch, centers, lpg_centers, budget):
    """중심점마다 휘발유·경유·고급유(LPG 중심은 LPG) 반경검색. 휘발유·경유·LPG가 0건이면 한도 소진으로 보고 멈춘다.

    반환: (주유소별 가격, 끝까지 받았는지)
    """
    stations, ok = {}, True
    jobs = ([(c, p) for c in centers for p in ("B027", "D047")] + [(c, "K015") for c in lpg_centers]
            + [(c, "B034") for c in centers])  # 고급유는 맨 뒤: 한도가 그 사이에 끊겨도 기본 가격은 먼저 받는다
    for (x, y), prodcd in jobs:
        if not budget.take():
            return stations, False
        try:
            resp = fetch("aroundAll.do", {"x": x, "y": y, "radius": RADIUS, "sort": 2, "prodcd": prodcd})
        except OSError:
            ok = False
            continue
        rows = parse_around(resp, prodcd)
        if not rows and prodcd not in OPTIONAL:  # 중심이 주유소 자리라 진짜 0건일 수 없다
            return stations, False
        _add(stations, rows)
    return stations, ok


def _days_between(a, b):
    try:
        return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).days
    except (TypeError, ValueError):
        return 0


def discover(fetch, details, disc, budget, grid=None, reserve=0, now=None):
    """대전 전체 격자를 회차를 넘겨 이어 훑어 새 주유소를 찾고 상세(주소·전화)를 받는다.

    disc(상태, 제자리 갱신): done 끝난 "격자번호:제품", pending 상세를 아직 못 받은 주유소, completed_at.
    0건 응답은 같은 회차 뒤 호출이 응답했을 때만 끝난 것으로 친다(한도 소진과 구분).
    예산은 reserve만큼 남기고 쓴다. 반환: 새 상세가 더해진 details.
    """
    grid = grid if grid is not None else daejeon_grid()
    if disc.get("completed_at") and now and _days_between(disc["completed_at"], now) >= REDISCOVER_DAYS:
        disc["done"], disc["completed_at"] = [], None
    done, pending = set(disc.get("done", [])), list(disc.get("pending", []))
    details = dict(details)
    if not disc.get("completed_at"):
        unconfirmed, stop = [], False
        for i, (x, y) in enumerate(grid):
            for prodcd in DISCOVER_PRODUCTS:
                key = f"{i}:{prodcd}"
                if key in done:
                    continue
                if budget.left() <= reserve or not budget.take():
                    stop = True
                    break
                try:
                    resp = fetch("aroundAll.do", {"x": x, "y": y, "radius": RADIUS, "sort": 2, "prodcd": prodcd})
                except OSError:
                    continue
                rows = parse_around(resp, prodcd)
                if not rows:
                    unconfirmed.append(key)
                    continue
                done.add(key)
                done.update(unconfirmed)
                unconfirmed = []
                for r in rows:
                    if r["uni_id"] not in details and r["uni_id"] not in pending:
                        pending.append(r["uni_id"])
            if stop:
                break
        good = next((k for k in sorted(done) if k.endswith(":B027")), None)
        if unconfirmed and good and budget.left() > reserve and budget.take():
            gx, gy = grid[int(good.split(":")[0])]  # 응답이 있던 자리를 다시 물어 살아 있으면 0건을 믿는다
            try:
                if parse_around(fetch("aroundAll.do", {"x": gx, "y": gy, "radius": RADIUS, "sort": 2,
                                                       "prodcd": "B027"}), "B027"):
                    done.update(unconfirmed)
            except OSError:
                pass
        if all(f"{i}:{p}" in done for i in range(len(grid)) for p in DISCOVER_PRODUCTS):
            disc["completed_at"] = now
    still, blocked = [], False
    for uid in pending:
        if uid in details:
            continue
        if blocked or budget.left() <= reserve or not budget.take():
            still.append(uid)
            continue
        try:
            d = parse_detail(fetch("detailById.do", {"id": uid}))
        except OSError:
            still.append(uid)
            continue
        if not d:  # 있는 주유소의 상세가 비면 한도 소진
            blocked = True
            still.append(uid)
            continue
        d.pop("prices", None)  # 가격은 반경검색 값을 쓴다
        details[uid] = d
    disc["done"], disc["pending"] = sorted(done), still
    return details
