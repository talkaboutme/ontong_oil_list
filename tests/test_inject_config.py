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
