"""site/ → _site/ 로 복사하면서 카카오 키와 AdSense 광고 설정을 넣는다 (배포 직전에 실행).

환경 변수: KAKAO_JS_KEY, ADSENSE_CLIENT(ca-pub-…), ADSENSE_SLOT(숫자). 광고 값이 없으면 광고 칸을 만들지 않는다.
"""
import datetime
import html as htmllib
import json
import os
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SAFE_KEY = re.compile(r"[A-Za-z0-9]+")
SAFE_CLIENT = re.compile(r"ca-pub-\d{10,20}")
SAFE_SLOT = re.compile(r"\d{5,20}")


def _ok(pattern, value):
    return value if value and pattern.fullmatch(value) else None


def render(html, kakao_key, client, slot):
    key = _ok(SAFE_KEY, kakao_key) or "%%KAKAO_JS_KEY%%"
    html = html.replace("%%KAKAO_JS_KEY%%", key)
    client, slot = _ok(SAFE_CLIENT, client), _ok(SAFE_SLOT, slot)
    if client:  # 사이트 확인(심사)·자동 광고용 코드 — 배너 칸은 광고 단위(slot)가 있을 때만
        head = (f'<meta name="google-adsense-account" content="{client}">\n  '
                f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={client}" '
                'crossorigin="anonymous"></script>')
        html = html.replace("<!--ADSENSE_HEAD-->", head)
    if client and slot:
        unit = (f'<ins class="adsbygoogle" style="display:inline-block;width:320px;height:50px" '
                f'data-ad-client="{client}" data-ad-slot="{slot}"></ins>'
                '<script>(adsbygoogle = window.adsbygoogle || []).push({});</script>')
        html = html.replace("<!--ADSENSE_SLOT-->", unit)
        html = html.replace("<body>", '<body data-ad="1">', 1)
    return html


FUELS = {"gasoline": "휘발유", "diesel": "경유", "premium": "고급유", "lpg": "LPG"}


def _won(v):
    return f"{v:,}원"


def _effective(price, rate):
    return int(price * (100 - rate) / 100 + 0.5)


def prerender(html, data):
    """주유소 목록과 요약 글을 페이지 HTML에 미리 넣는다.

    화면을 그리기 전(또는 스크립트를 실행하지 않는 검색·광고 크롤러)에도 실제 내용이 보이게 하려는 것.
    화면이 뜨면 app.js가 같은 데이터로 목록을 다시 그린다.
    """
    meta, stations = data.get("meta", {}), data.get("stations", [])
    rate = meta.get("cashback_rate") or 0
    esc = htmllib.escape

    def cheapest(fuel):
        priced = [s for s in stations if (s.get("prices") or {}).get(fuel) is not None]
        return min(priced, key=lambda s: s["prices"][fuel]) if priced else None

    parts = [f"대전 온통대전 캐시백 주유소 {len(stations)}곳"]
    for fuel in ("gasoline", "diesel"):
        c = cheapest(fuel)
        if c:
            parts.append(f"{FUELS[fuel]} 최저 {_won(c['prices'][fuel])}({esc(c['name'])})")
    at = meta.get("prices_at") or ""
    m = re.match(r"\d{4}-(\d{2})-(\d{2})T(\d{2}:\d{2})", at)
    if m:
        parts.append(f"{int(m.group(1))}월 {int(m.group(2))}일 {m.group(3)} 오피넷 가격 기준")
    summary = " · ".join(parts)

    def key(s):
        g = (s.get("prices") or {}).get("gasoline")
        return (g is None, g or 0, s.get("name", ""))

    items = []
    for s in sorted(stations, key=key):
        p = s.get("prices") or {}
        main = next((f for f in FUELS if p.get(f) is not None), None)
        if main:
            line = (f"{FUELS[main]} {_won(p[main])} → 캐시백 {rate}% 적용 {_won(_effective(p[main], rate))}")
        else:
            line = "가격 정보 없음"
        others = [f"{FUELS[f]} {_won(p[f])}" for f in FUELS if f != main and p.get(f) is not None]
        others.append(esc(s.get("address") or "주소 없음"))
        items.append(f'<li class="item"><span class="name">{esc(s.get("name", ""))}</span>'
                     f'<span class="meta">{line}</span><span class="meta other">{" · ".join(others)}</span></li>')
    html = html.replace("<!--SUMMARY-->", summary)
    return html.replace("<!--STATIONS_LIST-->", "".join(items) or '<li class="empty">주유소 정보를 불러오는 중…</li>')


SITE_URL = "https://talkaboutme.site/"
GA_ID = "G-M8704M5YLV"  # 구글 애널리틱스 4 '온통주유 웹' 스트림 측정 ID (공개되는 값)
SAFE_GA = re.compile(r"G-[A-Z0-9]{4,14}")


def analytics(html, ga_id):
    """방문자 통계(GA4) 코드를 <!--ANALYTICS--> 자리에 넣는다. 측정 ID 모양이 아니면 그대로 둔다."""
    if not ga_id or not SAFE_GA.fullmatch(ga_id):
        return html
    tag = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={ga_id}"></script>\n'
           "  <script>window.dataLayer = window.dataLayer || [];"
           "function gtag(){dataLayer.push(arguments);}"
           f"gtag('js', new Date());gtag('config', '{ga_id}');</script>")
    return html.replace("<!--ANALYTICS-->", tag)


def page_urls(root, base):
    """root 아래 모든 .html 페이지의 공개 주소 (index.html은 폴더 주소로)."""
    urls = []
    for page in sorted(pathlib.Path(root).rglob("*.html")):
        if re.fullmatch(r"google[0-9a-f]+\.html", page.name):  # 서치 콘솔 소유 확인 파일은 사이트맵에서 뺀다
            continue
        rel = page.relative_to(root).as_posix()
        urls.append(base + (rel[: -len("index.html")] if rel.endswith("index.html") else rel))
    return sorted(urls)


def sitemap_xml(urls, today):
    rows = "".join(f"<url><loc>{htmllib.escape(u)}</loc><lastmod>{today}</lastmod></url>\n" for u in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + rows + "</urlset>\n")


def main():
    src, dst = ROOT / "site", ROOT / "_site"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("tests"))
    (dst / ".nojekyll").write_text("")
    key = os.environ.get("KAKAO_JS_KEY")
    client, slot = os.environ.get("ADSENSE_CLIENT"), os.environ.get("ADSENSE_SLOT")
    data_file = dst / "data" / "stations.json"
    data = json.loads(data_file.read_text(encoding="utf-8")) if data_file.exists() else {}
    for page in dst.rglob("*.html"):  # 카카오 키·애드센스 코드(자리가 있는 페이지만), 첫 화면에 주유소 목록 미리 넣기
        text = render(page.read_text(encoding="utf-8"), key, client, slot)
        text = analytics(text, os.environ.get("GA_ID") or GA_ID)
        page.write_text(prerender(text, data), encoding="utf-8")
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
    base = os.environ.get("SITE_URL") or SITE_URL  # 개인 도메인을 연결하면 저장소 변수 SITE_URL로 바꾼다
    base = base if base.endswith("/") else base + "/"
    (dst / "sitemap.xml").write_text(sitemap_xml(page_urls(dst, base), today), encoding="utf-8")
    ads = "배너 켜짐" if _ok(SAFE_CLIENT, client) and _ok(SAFE_SLOT, slot) else ("사이트 확인 코드만" if _ok(SAFE_CLIENT, client) else "꺼짐")
    print(f"::notice title=site::카카오 키 {'있음' if _ok(SAFE_KEY, key) else '없음(지도 안 뜸)'}, 광고 {ads}")
    if not (dst / "data" / "stations.json").exists():
        print("site/data/stations.json이 없습니다. build_stations.py를 먼저 실행하세요.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
