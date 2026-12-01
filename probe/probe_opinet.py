"""오피넷 호출 상태 진단 (임시). 키는 출력하지 않는다."""
import json, os, sys, urllib.parse, urllib.request
sys.path.insert(0, "scripts")
import opinet
key = os.environ["OPINET_KEY"]
uid = next(iter(json.load(open("data/opinet_details.json"))))
x, y = opinet.to_katec(127.3845, 36.3504)
calls = [
    ("detailById.do", {"id": uid}),
    ("aroundAll.do", {"x": x, "y": y, "radius": 5000, "sort": 1, "prodcd": "B027"}),
    ("searchByName.do", {"osnm": "가양", "area": "17"}),
    ("avgSidoPrice.do", {"sido": "17"}),
]
for api, p in calls:
    q = dict(p, out="json", certkey=key)
    try:
        with urllib.request.urlopen(opinet.BASE + api + "?" + urllib.parse.urlencode(q), timeout=30) as r:
            hdr = {k: v for k, v in r.headers.items() if "limit" in k.lower() or "remain" in k.lower()}
            body = r.read().decode("utf-8")
        oil = json.loads(body).get("RESULT", {}).get("OIL", [])
        msg = f"{api}: HTTP {r.status}, 건수 {len(oil)}, 헤더 {hdr}, 앞부분 {body[:160]}"
    except Exception as e:  # noqa: BLE001
        msg = f"{api}: 오류 {type(e).__name__} {str(e)[:120]}"
    print("::notice title=probe::" + msg.replace(key, "***"))
