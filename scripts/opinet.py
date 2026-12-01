"""오피넷(한국석유공사) Open API로 대전 주유소의 좌표·가격·주소를 모은다.

- aroundAll.do: 기준점(KATEC) 반경 5000m 이내 주유소와 제품별 가격
- detailById.do: 주유소 주소(도로명·지번)·전화 (처음 보는 주유소만 호출해 캐시)
"""
import json
import math
import time
import urllib.parse
import urllib.request

from pyproj import Transformer

BASE = "https://www.opinet.co.kr/api/"
KATEC = ("+proj=tmerc +lat_0=38 +lon_0=128 +k=0.9999 +x_0=400000 +y_0=600000 +ellps=bessel "
         "+units=m +no_defs +towgs84=-115.80,474.99,674.11,1.16,-2.31,-1.63,6.43")
PRODUCTS = {"B027": "gasoline", "D047": "diesel", "K015": "lpg"}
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


def collect(fetch, details, grid=None, log=print):
    """격자마다 제품별 반경 검색 → 주유소별 좌표·가격. 처음 보는 주유소만 상세조회."""
    stations = {}
    failed = []
    counts = []
    empty_sample = None
    for x, y in (grid if grid is not None else daejeon_grid()):
        for prodcd, key in PRODUCTS.items():
            try:
                resp = fetch("aroundAll.do", {"x": x, "y": y, "radius": RADIUS, "sort": 2, "prodcd": prodcd})
            except OSError as e:
                lng, lat = to_wgs84(x, y)
                failed.append(f"{lat:.3f},{lng:.3f} {prodcd}")
                log(f"격자 ({x:.0f},{y:.0f}) {prodcd} 건너뜀: {e}")
                continue
            rows = parse_around(resp, prodcd)
            counts.append(len(rows))
            if not rows and empty_sample is None:
                empty_sample = json.dumps(resp, ensure_ascii=False)[:300]
            for row in rows:
                st = stations.setdefault(row["uni_id"], {
                    "uni_id": row["uni_id"], "name": row["name"], "brand": row["brand"],
                    "x": row["x"], "y": row["y"], "prices": {v: None for v in PRODUCTS.values()},
                })
                if row["price"] is not None:
                    st["prices"][key] = row["price"]
    details = dict(details)
    for uni_id in stations:
        if uni_id in details:
            continue
        try:
            d = parse_detail(fetch("detailById.do", {"id": uni_id}))
        except OSError as e:
            log(f"상세 {uni_id} 실패: {e}")
            continue
        if d:
            d.pop("prices", None)  # 가격은 매번 반경 검색 값을 쓴다
            details[uni_id] = d
    log(f"오피넷: 주유소 {len(stations)}곳, 성공 호출 {len(counts)}건(호출당 최다 {max(counts, default=0)}곳), "
        f"실패 {len(failed)}건 {failed[:12]}, 빈 결과 {counts.count(0)}건 예: {empty_sample}, 상세 캐시 {len(details)}곳")
    return stations, details
