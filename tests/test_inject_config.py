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


def test_every_page_has_a_place_for_the_adsense_code():
    for page in sorted((ROOT / "site").glob("*.html")):
        assert "<!--ADSENSE_HEAD-->" in page.read_text(encoding="utf-8"), page.name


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
