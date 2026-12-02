"""site/ → _site/ 로 복사하면서 카카오 키와 AdSense 광고 설정을 넣는다 (배포 직전에 실행).

환경 변수: KAKAO_JS_KEY, ADSENSE_CLIENT(ca-pub-…), ADSENSE_SLOT(숫자). 광고 값이 없으면 광고 칸을 만들지 않는다.
"""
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


def main():
    src, dst = ROOT / "site", ROOT / "_site"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("tests"))
    (dst / ".nojekyll").write_text("")
    key = os.environ.get("KAKAO_JS_KEY")
    client, slot = os.environ.get("ADSENSE_CLIENT"), os.environ.get("ADSENSE_SLOT")
    for page in dst.glob("*.html"):  # 모든 페이지에 카카오 키·애드센스 코드 (이용 안내·개인정보 페이지 포함)
        page.write_text(render(page.read_text(encoding="utf-8"), key, client, slot), encoding="utf-8")
    ads = "배너 켜짐" if _ok(SAFE_CLIENT, client) and _ok(SAFE_SLOT, slot) else ("사이트 확인 코드만" if _ok(SAFE_CLIENT, client) else "꺼짐")
    print(f"::notice title=site::카카오 키 {'있음' if _ok(SAFE_KEY, key) else '없음(지도 안 뜸)'}, 광고 {ads}")
    if not (dst / "data" / "stations.json").exists():
        print("site/data/stations.json이 없습니다. build_stations.py를 먼저 실행하세요.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
