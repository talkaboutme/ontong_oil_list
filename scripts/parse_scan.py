"""온통대전 '가맹점 찾기 → 주유소' 화면 덤프(raw scan)에서 주유소 목록을 뽑는다.

입력: 수집 앱이 올린 data/raw/scan-*.json (docs/superpowers/plans/2026-12-01-phase1-collector.md 의 계약)
출력: data/partners.json
"""
import argparse
import json
import pathlib
import re
import sys

ANCHOR = re.compile(r"^\s*\[주유소\]\s*")
PHONE = re.compile(r"\d{2,4}-\d{3,4}-\d{4}")
PLACEHOLDER_PHONE = re.compile(r"\d{2,4}-0{3,4}-0{4}")
ADDRESS = re.compile(r"^대전(광역시)?\s")
NO_CASHBACK = re.compile(r"캐시백\s*미제공")
CASHBACK = re.compile(r"캐시백\s*제공")


def _labels(node):
    return [s for s in (node.get("text"), node.get("desc")) if s]


def _center_y(node):
    b = node["b"]
    return (b[1] + b[3]) / 2


def extract_items(page):
    """한 화면에서 주유소 항목을 위에서부터 뽑는다. 화면 아래로 잘린 항목은 complete=False."""
    nodes = page.get("nodes", [])
    anchors = sorted((n for n in nodes if n.get("text") and ANCHOR.match(n["text"])),
                     key=lambda n: n["b"][1])
    if not anchors:
        return []

    def region_start(anchor):
        b = anchor["b"]
        return b[1] - (b[3] - b[1])

    page_bottom = max(n["b"][3] for n in nodes)
    items = []
    for idx, anchor in enumerate(anchors):
        start = region_start(anchor)
        end = region_start(anchors[idx + 1]) if idx + 1 < len(anchors) else page_bottom + 1
        phone = address = cashback = None
        for node in nodes:
            if node is anchor or not (start <= _center_y(node) < end):
                continue
            for label in _labels(node):
                flat = re.sub(r"\s+", " ", label).strip()
                if NO_CASHBACK.search(flat):
                    cashback = False
                elif CASHBACK.search(flat):
                    cashback = True
                elif phone is None and PHONE.fullmatch(flat):
                    phone = None if PLACEHOLDER_PHONE.fullmatch(flat) else flat
                elif address is None and ADDRESS.match(flat):
                    address = flat
        items.append({
            "name": ANCHOR.sub("", anchor["text"]).strip(),
            "phone": phone,
            "address": address,
            "cashback": cashback,
            "top": anchor["b"][1],
            "complete": address is not None,
        })
    return items


def _merge_cashback(a, b):
    if a is None:
        return b
    if b is None or a == b:
        return a
    return None  # 제공/미제공이 서로 다르면 확인 필요


def parse_scan(scan):
    """모든 화면의 항목을 합쳐 중복을 없앤 주유소 목록(처음 나온 순서)을 돌려준다."""
    merged = {}
    order = []
    for page in scan.get("pages", []):
        for item in extract_items(page):
            key = (item["name"], item["address"])
            if key not in merged:
                merged[key] = dict(item)
                order.append(key)
                continue
            cur = merged[key]
            cur["cashback"] = _merge_cashback(cur["cashback"], item["cashback"])
            cur["phone"] = cur["phone"] or item["phone"]

    complete_names = {k[0] for k in order if merged[k]["complete"]}
    result = []
    for key in order:
        item = merged[key]
        if not item["complete"] and item["name"] in complete_names:
            continue  # 잘린 항목은 다음 화면의 온전한 항목으로 대체
        result.append({k: item[k] for k in ("name", "phone", "address", "cashback")})

    # 잘린 항목이 앞에 있었다면 그 자리를 온전한 항목이 차지하도록 첫 등장 순서를 이름 기준으로 맞춘다.
    first_seen = {}
    for key in order:
        first_seen.setdefault(key[0], len(first_seen))
    result.sort(key=lambda s: first_seen[s["name"]])
    return result


def build_partners(scan, source):
    stations = parse_scan(scan)
    return {
        "schema": 1,
        "scanned_at": scan.get("finished_at"),
        "source": source,
        "count": len(stations),
        "stations": stations,
    }


def latest_scan(raw_dir):
    files = sorted(pathlib.Path(raw_dir).glob("scan-*.json"))
    return files[-1] if files else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("scan", nargs="?", help="raw scan 파일 (생략 시 data/raw의 최신 파일)")
    ap.add_argument("-o", "--output", default="data/partners.json")
    args = ap.parse_args(argv)
    path = pathlib.Path(args.scan) if args.scan else latest_scan("data/raw")
    if path is None:
        print("data/raw에 scan 파일이 없습니다.", file=sys.stderr)
        return 1
    scan = json.loads(path.read_text(encoding="utf-8"))
    out = build_partners(scan, path.as_posix())
    pathlib.Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(args.output).write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    yes = sum(1 for s in out["stations"] if s["cashback"] is True)
    unknown = sum(1 for s in out["stations"] if s["cashback"] is None)
    print(f"{path}: 주유소 {out['count']}곳 (캐시백 제공 {yes}, 확인 필요 {unknown}) → {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
