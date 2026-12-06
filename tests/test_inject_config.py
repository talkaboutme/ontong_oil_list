import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import inject_config as ic  # noqa: E402

HTML = (ROOT / "site" / "index.html").read_text(encoding="utf-8")


def test_kakao_key_injected():
    out = ic.render(HTML, "abc123", None, None)
    assert "appkey=abc123&" in out
    assert "%%KAKAO_JS_KEY%%" not in out


def test_no_ads_without_client():
    out = ic.render(HTML, "k", None, None)
    assert "adsbygoogle" not in out
    assert 'data-ad="1"' not in out


def test_ads_with_client_and_slot():
    out = ic.render(HTML, "k", "ca-pub-1234567890123456", "9876543210")
    assert 'client=ca-pub-1234567890123456' in out
    assert 'data-ad-slot="9876543210"' in out
    assert '<body data-ad="1">' in out


def test_bad_values_are_ignored():
    out = ic.render(HTML, 'k"><script>', "ca-pub-1<x>", "1")
    assert "<script>\"" not in out and 'k"><script>' not in out
    assert "adsbygoogle" not in out


def test_client_only_adds_site_verification_but_no_banner():
    out = ic.render(HTML, "k", "ca-pub-1234567890123456", None)
    assert 'adsbygoogle.js?client=ca-pub-1234567890123456' in out
    assert '<meta name="google-adsense-account" content="ca-pub-1234567890123456">' in out
    assert 'class="adsbygoogle"' not in out
    assert 'data-ad="1"' not in out


SITE = ROOT / "site"
GUIDES = sorted(p for p in (SITE / "guide").glob("*.html") if p.name != "index.html")


def test_ad_code_only_on_content_pages_not_on_privacy():
    # 애드센스 '게시자 콘텐츠가 없는 화면에 광고' 정책: 개인정보처리방침 같은 안내 화면에는 광고 코드를 넣지 않는다
    for page in [SITE / "index.html", SITE / "about.html", SITE / "guide" / "index.html", *GUIDES]:
        assert "<!--ADSENSE_HEAD-->" in page.read_text(encoding="utf-8"), page.name
    assert "<!--ADSENSE_HEAD-->" not in (SITE / "privacy.html").read_text(encoding="utf-8")


def _text(html):
    import re
    html = re.sub(r"<(script|style)\b.*?</\1>", "", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def test_guides_are_real_articles_linked_from_the_guide_index_and_the_map():
    assert len(GUIDES) >= 4
    index = (SITE / "guide" / "index.html").read_text(encoding="utf-8")
    for page in GUIDES:
        html = page.read_text(encoding="utf-8")
        assert "<title>" in html and 'name="description"' in html, page.name
        assert len(_text(html)) >= 1500, (page.name, len(_text(html)))   # 글다운 분량
        assert 'href="../"' in html, page.name                             # 지도로 돌아가는 길
        assert f'href="{page.name}"' in index, page.name
    assert 'href="guide/"' in (SITE / "index.html").read_text(encoding="utf-8")
    assert 'href="guide/"' in (SITE / "about.html").read_text(encoding="utf-8")


def test_page_urls_cover_nested_pages_and_use_folder_urls_for_index(tmp_path):
    for name in ("index.html", "about.html", "guide/index.html", "guide/a.html", "data/x.json", "google0123abcd.html"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("x")
    base = "https://talkaboutme.site/"
    assert ic.page_urls(tmp_path, base) == [base, base + "about.html", base + "guide/", base + "guide/a.html"]


def test_sitemap_lists_every_url_with_lastmod():
    xml = ic.sitemap_xml(["https://a.b/x/", "https://a.b/x/g&h.html"], "2026-12-05")
    assert xml.startswith('<?xml version="1.0" encoding="UTF-8"?>')
    assert "<loc>https://a.b/x/</loc><lastmod>2026-12-05</lastmod>" in xml
    assert "g&amp;h.html" in xml


DATA = {
    "meta": {"prices_at": "2026-12-03T04:13:00+09:00", "cashback_rate": 13},
    "stations": [
        {"id": "B", "name": "비싼주유소", "address": "대전 중구 계룡로 1", "prices": {"gasoline": 1900, "diesel": 1800, "premium": None, "lpg": None}},
        {"id": "A", "name": "싼<주유소>", "address": "대전 서구 도산로 213", "prices": {"gasoline": 1700, "diesel": 1650, "premium": 2100, "lpg": None}},
        {"id": "L", "name": "가스충전소", "address": "대전 유성구 대학로 9", "prices": {"gasoline": None, "diesel": None, "premium": None, "lpg": 1050}},
    ],
}


def test_prerender_puts_station_list_and_summary_into_the_page_html():
    out = ic.prerender(HTML, DATA)
    assert "<!--STATIONS_LIST-->" not in out and "<!--SUMMARY-->" not in out
    assert "싼&lt;주유소&gt;" in out and "싼<주유소>" not in out          # 이름은 안전하게
    assert out.index("싼&lt;주유소&gt;") < out.index("비싼주유소")          # 휘발유 싼 순
    assert "대전 서구 도산로 213" in out
    assert "1,700원" in out and "1,479원" in out                           # 캐시백 13% 적용가
    assert "캐시백 주유소 3곳" in out and "12월 3일 04:13" in out


def test_main_renders_every_page(tmp_path, monkeypatch):
    monkeypatch.setattr(ic, "ROOT", tmp_path)
    site = tmp_path / "site"
    (site / "data").mkdir(parents=True)
    (site / "data" / "stations.json").write_text("{}")
    for name in ("index.html", "about.html"):
        (site / name).write_text("<html><head><!--ADSENSE_HEAD--></head><body></body></html>")
    monkeypatch.setenv("ADSENSE_CLIENT", "ca-pub-1234567890123456")
    monkeypatch.delenv("ADSENSE_SLOT", raising=False)
    assert ic.main() == 0
    for name in ("index.html", "about.html"):
        assert "google-adsense-account" in (tmp_path / "_site" / name).read_text()


def test_site_root_serves_ads_txt_and_sitemap_uses_the_custom_domain():
    # 개인 도메인(talkaboutme.site)에서는 이 사이트가 도메인 첫 화면이라 ads.txt도 여기서 낸다
    assert (SITE / "ads.txt").read_text().strip() == "google.com, pub-6005025488880971, DIRECT, f08c47fec0942fa0"
    assert ic.SITE_URL == "https://talkaboutme.site/"


def test_search_console_verification_file_is_served():
    files = list(SITE.glob("google*.html"))
    assert len(files) == 1
    assert files[0].read_text().strip() == f"google-site-verification: {files[0].name}"


def test_robots_txt_allows_crawling_and_points_to_the_sitemap():
    robots = (SITE / "robots.txt").read_text()
    assert "Disallow: /\n" not in robots
    assert "Sitemap: https://talkaboutme.site/sitemap.xml" in robots


def test_analytics_adds_gtag_for_a_valid_measurement_id_only():
    page = "<head>\n<!--ANALYTICS-->\n</head>"
    out = ic.analytics(page, "G-M8704M5YLV")
    assert "https://www.googletagmanager.com/gtag/js?id=G-M8704M5YLV" in out
    assert "gtag('config', 'G-M8704M5YLV')" in out and "<!--ANALYTICS-->" not in out
    for bad in ("", None, "G-bad id", "UA-12345-1", "G-<script>"):
        assert ic.analytics(page, bad) == page


def test_every_page_has_a_place_for_analytics():
    for page in sorted(SITE.rglob("*.html")):
        if page.name.startswith("google"):
            continue
        assert "<!--ANALYTICS-->" in page.read_text(encoding="utf-8"), page.name


def test_default_measurement_id_is_the_talkaboutme_site_stream():
    assert ic.GA_ID == "G-M8704M5YLV"
