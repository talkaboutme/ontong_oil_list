"""제휴 목록(data/partners.json)과 오피넷 주유소를 맞춰 웹이 읽을 site/data/stations.json을 만든다.

매칭 순서: 도로명 주소 → 지번 주소 → 전화번호 → (같은 구·같은 길 + 비슷한 상호).
오피넷에 없는 캐시백 주유소는 카카오 주소검색으로 좌표만 얻는다(가격 정보 없음).
"""
import difflib
import json
import math
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import opinet

GU = r"(동구|중구|서구|유성구|대덕구)"
ROAD = re.compile(GU + r"(.+?(?:로|길))(\d+번?길)?(\d+(?:-\d+)?)")
JIBUN = re.compile(GU + r"([가-힣0-9]+?(?:동|가|리))산?(\d+(?:-\d+)?)")
CORP = re.compile(r"\(주\)|㈜|\(유\)|\(자\)|\(합\)|주식회사|유한회사|합자회사|\s")
GENERIC = re.compile(r"주유소|충전소|셀프")
KST = timezone(timedelta(hours=9))
RESERVE = 70  # 새 주유소 찾기는 오늘 남은 두 회차의 가격 호출 몫을 남기고 쓴다


def _clean(addr):
    s = re.sub(r"\(.*?\)", "", addr or "")
    s = s.replace("광역시", "").replace(",", "")
    return re.sub(r"\s+", "", s)


def addr_key(addr):
    """주소 비교 키: ('road', 구, 길이름, 번호) 또는 ('jibun', 구, 동, 번지)."""
    s = _clean(addr)
    if not s:
        return None
    m = ROAD.search(s)
    if m and not re.fullmatch(r".*(동|가|리)", m.group(2)):
        return ("road", m.group(1), m.group(2) + (m.group(3) or ""), m.group(4))
    m = JIBUN.search(s)
    if m:
        return ("jibun", m.group(1), m.group(2), m.group(3))
    return None


def phone_key(phone):
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) < 9 or re.fullmatch(r"0\d{1,2}0+", digits):
        return None
    return digits


def name_core(name):
    return GENERIC.sub("", CORP.sub("", name or ""))


class Index:
    def __init__(self, details):
        self.by_key, self.by_phone, self.by_place = {}, {}, {}
        for uid, d in details.items():
            for a in (d.get("road_addr"), d.get("jibun_addr")):
                k = addr_key(a)
                if k:
                    self.by_key.setdefault(k, uid)
                    self.by_place.setdefault(k[:3], []).append(uid)
            p = phone_key(d.get("phone"))
            if p:
                self.by_phone.setdefault(p, uid)
        self.details = details

    def match(self, partner):
        k = addr_key(partner.get("address"))
        if k and k in self.by_key:
            return self.by_key[k], k[0]
        p = phone_key(partner.get("phone"))
        if p and p in self.by_phone:
            return self.by_phone[p], "phone"
        if k:  # 같은 구·같은 길(동)에서 상호가 비슷할 때만 — 상호만으로는 지점을 구분할 수 없다
            core = name_core(partner.get("name"))
            for uid in self.by_place.get(k[:3], []):
                other = name_core(self.details[uid].get("name"))
                if core and other and difflib.SequenceMatcher(None, core, other).ratio() >= 0.8:
                    return uid, "name"
        return None, None


def price_targets(partners, details):
    """가격을 받아야 할 자리: 매칭된 캐시백 주유소 좌표, 그 가운데 LPG 파는 곳(Y·C) 좌표."""
    idx = Index(details)
    pts, lpg = [], []
    for p in partners:
        if p.get("cashback") is not True:
            continue
        uid, _ = idx.match(p)
        d = details.get(uid) if uid else None
        if not d or d.get("x") is None or d.get("y") is None:
            continue
        pt = (d["x"], d["y"])
        if pt not in pts:
            pts.append(pt)
            if d.get("lpg_yn") in ("Y", "C"):
                lpg.append(pt)
    return pts, lpg


def prices_fresh(prices_at, now, minutes):
    """코드만 바꿔 배포할 때는 최근 가격을 다시 받지 않는다 (오피넷 하루 한도 아끼기)."""
    if not prices_at or minutes <= 0:
        return False
    try:
        return datetime.fromisoformat(now) - datetime.fromisoformat(prices_at) < timedelta(minutes=minutes)
    except ValueError:
        return False


def _uncovered(points, centers, radius=4800):
    return [p for p in points if all(math.dist(p, c) > radius for c in centers)]


def merge_last(stations, last):
    merged = {uid: {**st, "prices": dict(st["prices"])} for uid, st in stations.items()}
    for uid, prices in (last or {}).items():
        st = merged.setdefault(uid, {"uni_id": uid, "prices": {k: None for k in opinet.PRODUCTS.values()}})
        for k, v in prices.items():
            if st["prices"].get(k) is None and v is not None:
                st["prices"][k] = v
    return merged


def build(partners, stations, details, geocode, rate, prices_at, scanned_at):
    idx = Index(details)
    out, dropped, pos_of, merged = [], [], {}, 0
    empty = {k: None for k in opinet.PRODUCTS.values()}
    for p in partners:
        if p.get("cashback") is not True:
            continue
        uid, reason = idx.match(p)
        phone = p.get("phone") if phone_key(p.get("phone")) else None
        compact = re.sub(r"\s+", "", p.get("address") or "")
        key = uid or (("addr:" + compact) if compact else None)
        if key and key in pos_of:  # 한 주유소에 가맹점 등록이 둘 이상 (법인명·옛 상호) → 핀 하나, 오피넷 상호로
            merged += 1
            st = out[pos_of[key]]
            if uid and details[uid].get("name"):
                st["name"] = details[uid]["name"]
            st["phone"] = st["phone"] or phone
            continue
        if uid:
            d = details[uid]
            lng, lat = opinet.to_wgs84(d["x"], d["y"])
            prices = dict((stations.get(uid) or {}).get("prices") or empty)
            phone = phone or d.get("phone")
            brand = d.get("brand")
        else:
            pos = geocode(p.get("address"))
            if not pos:
                dropped.append({"name": p.get("name"), "address": p.get("address")})
                continue
            lat, lng = pos
            prices, brand, reason, uid = dict(empty), None, "geocode", None
        if key:
            pos_of[key] = len(out)
        out.append({
            "id": uid or "p" + str(abs(hash(p.get("address"))) % 10**8),
            "name": p.get("name"),
            "address": (p.get("address") or "").strip() or None,
            "phone": phone,
            "lat": round(lat, 6),
            "lng": round(lng, 6),
            "brand": brand,
            "prices": prices,
            "match": reason,
        })
    return {
        "meta": {
            "prices_at": prices_at,
            "partners_scanned_at": scanned_at,
            "cashback_rate": rate,
            "count": len(out),
            "source_prices": "오피넷(한국석유공사)",
            "source_partners": "온통대전 앱 가맹점 찾기",
        },
        "stations": out,
        "report": {"dropped": dropped, "merged": merged, "by_match": _count(s["match"] for s in out)},
    }


def _count(items):
    c = {}
    for i in items:
        c[i] = c.get(i, 0) + 1
    return c


def kakao_geocoder(rest_key, cache):
    stats = {"key": bool(rest_key), "ok": 0, "none": 0, "fail": 0, "error": ""}

    def geocode(address):
        if not address:
            return None
        if address in cache:
            return tuple(cache[address]) if cache[address] else None
        pos = None
        if rest_key:
            url = "https://dapi.kakao.com/v2/local/search/address.json?" + urllib.parse.urlencode({"query": address})
            req = urllib.request.Request(url, headers={"Authorization": f"KakaoAK {rest_key}"})
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    docs = json.loads(r.read().decode("utf-8")).get("documents") or []
                if docs:
                    pos = (float(docs[0]["y"]), float(docs[0]["x"]))
            except urllib.error.HTTPError as e:
                stats["fail"] += 1
                body = e.read().decode("utf-8", "replace")[:160]
                stats["error"] = f"HTTP {e.code} {body}".replace(rest_key, "***")
                return None  # 실패는 캐시하지 않는다
            except Exception as e:  # noqa: BLE001
                stats["fail"] += 1
                stats["error"] = type(e).__name__
                return None
            stats["ok" if pos else "none"] += 1
            cache[address] = list(pos) if pos else None
        return pos
    geocode.stats = stats
    return geocode


def _load(path, default):
    p = pathlib.Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def _save(path, data):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main():
    key = os.environ.get("OPINET_KEY")
    if not key:
        print("OPINET_KEY가 없습니다.", file=sys.stderr)
        return 1
    partners = _load("data/partners.json", {"stations": []})
    rate = _load("config/cashback.json", {"rate": 13})["rate"]
    details = _load("data/opinet_details.json", {})
    cache = _load("data/geocode_cache.json", {})
    last = _load("data/last_prices.json", {})

    state = _load("data/opinet_state.json", {})
    started = datetime.now(KST).replace(microsecond=0)
    now = started.isoformat()
    budget = opinet.Budget(state, started.date().isoformat())
    fetch = opinet.make_fetch(key)

    pts, lpg = price_targets(partners["stations"], details)
    centers, lpg_centers = opinet.cover_centers(pts), opinet.cover_centers(lpg)
    disc = state.setdefault("discovery", {})
    skipped = prices_fresh(state.get("prices_at"), now, int(os.environ.get("PRICE_MIN_AGE_MIN") or 0))
    if skipped:
        stations, ok = {}, False
        print("::notice title=opinet::최근에 받은 가격이 있어 이번 배포에서는 오피넷을 부르지 않음")
    else:
        stations, ok = opinet.fetch_prices(fetch, centers, lpg_centers, budget)
    if ok:
        known = len(details)
        details = opinet.discover(fetch, details, disc, budget, reserve=RESERVE, now=now)
        if len(details) > known:  # 새로 찾은 주유소가 캐시백 가맹점이면 이번에 바로 가격까지
            pts2, lpg2 = price_targets(partners["stations"], details)
            more, _ = opinet.fetch_prices(fetch, opinet.cover_centers(_uncovered(pts2, centers)),
                                            opinet.cover_centers(_uncovered(lpg2, lpg_centers)), budget)
            for uid, st in more.items():
                stations.setdefault(uid, st)
    if stations:
        state["prices_at"] = now
    status = "건너뜀, 직전 가격 유지" if skipped else ("정상" if ok else "한도 소진 또는 오류로 중단, 직전 가격 유지")
    print(f"::notice title=opinet::가격 {len(stations)}곳 ({status}), "
          f"오늘 호출 {state['calls']}/{budget.cap}, 탐색 {len(disc.get('done', []))}/{2 * len(opinet.daejeon_grid())}, "
          f"상세 대기 {len(disc.get('pending', []))}, 상세 {len(details)}곳")
    stations = merge_last(stations, last)
    geocode = kakao_geocoder(os.environ.get("KAKAO_REST_KEY"), cache)
    out = build(partners["stations"], stations, details, geocode,
                rate, state.get("prices_at"), partners.get("scanned_at"))
    g = geocode.stats
    print(f"::notice title=geocode::REST 키 {'있음' if g['key'] else '없음'}, 찾음 {g['ok']}, 결과 없음 {g['none']}, "
          f"실패 {g['fail']} {g['error']}")

    report = out.pop("report")
    _save("site/data/stations.json", out)
    _save("data/match_report.json", report)
    _save("data/opinet_details.json", details)
    _save("data/geocode_cache.json", cache)
    _save("data/last_prices.json", {uid: st["prices"] for uid, st in stations.items()})
    _save("data/opinet_state.json", state)
    with_price = sum(1 for s in out["stations"] if any(v is not None for v in s["prices"].values()))
    print(f"::notice title=stations::캐시백 주유소 {out['meta']['count']}곳 (가격 있음 {with_price}), "
          f"매칭 {report['by_match']}, 빠짐 {len(report['dropped'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
