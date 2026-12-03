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


def test_ad_code_only_on_content_pages_not_on_privacy():
    # 애드센스 '게시자 콘텐츠가 없는 화면에 광고' 정책: 개인정보처리방침 같은 안내 화면에는 광고 코드를 넣지 않는다
    for name in ("index.html", "about.html"):
        assert "<!--ADSENSE_HEAD-->" in (ROOT / "site" / name).read_text(encoding="utf-8"), name
    assert "<!--ADSENSE_HEAD-->" not in (ROOT / "site" / "privacy.html").read_text(encoding="utf-8")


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
