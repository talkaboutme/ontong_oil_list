"""홈 화면 아이콘 만들기: 청록(온통대전 캐시백 제공 표시 색) 바탕에 흰 주유기.

python scripts/make_icons.py  →  site/icons/*.png
"""
import pathlib

from PIL import Image, ImageDraw

TEAL = (31, 122, 110, 255)
WHITE = (255, 255, 255, 255)
OUT = pathlib.Path(__file__).resolve().parents[1] / "site" / "icons"
S = 1024  # 크게 그린 뒤 줄여서 가장자리를 매끄럽게


def pump(draw, cx, cy, scale):
    """가로세로 약 0.62*scale 크기의 주유기 그림 (중심 cx, cy)."""
    u = scale / 100
    x0, y0 = cx - 30 * u, cy - 31 * u
    # 몸통
    draw.rounded_rectangle([x0, y0, x0 + 38 * u, y0 + 62 * u], radius=6 * u, fill=WHITE)
    # 받침
    draw.rounded_rectangle([x0 - 4 * u, y0 + 56 * u, x0 + 42 * u, y0 + 64 * u], radius=3 * u, fill=WHITE)
    # 창 (청록)
    draw.rounded_rectangle([x0 + 7 * u, y0 + 7 * u, x0 + 31 * u, y0 + 25 * u], radius=3 * u, fill=TEAL)
    # 호스: 몸통 오른쪽에서 위로 꺾여 노즐
    w = int(5 * u)
    draw.line([(x0 + 38 * u, y0 + 40 * u), (x0 + 48 * u, y0 + 40 * u), (x0 + 52 * u, y0 + 36 * u),
               (x0 + 52 * u, y0 + 12 * u), (x0 + 46 * u, y0 + 4 * u)], fill=WHITE, width=w, joint="curve")
    draw.rounded_rectangle([x0 + 49 * u, y0 + 10 * u, x0 + 57 * u, y0 + 22 * u], radius=2 * u, fill=WHITE)


def icon(size, maskable=False, rounded=True):
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if maskable or not rounded:
        d.rectangle([0, 0, S, S], fill=TEAL)  # 가장자리까지 채움 (안드로이드가 모양을 잘라 씀)
    else:
        d.rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.22), fill=TEAL)
    # 마스크용은 안전 영역(가운데 80%) 안에 들어가게 더 작게
    pump(d, S * 0.5, S * 0.5, S * (0.62 if maskable else 0.8))
    return img.resize((size, size), Image.LANCZOS)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    icon(192).save(OUT / "icon-192.png")
    icon(512).save(OUT / "icon-512.png")
    icon(512, maskable=True).save(OUT / "icon-maskable-512.png")
    icon(180, rounded=False).convert("RGB").save(OUT / "apple-touch-icon.png")  # iOS는 투명 없이, 모서리는 iOS가 깎음
    icon(32).save(OUT / "favicon-32.png")
    print("아이콘 저장:", sorted(p.name for p in OUT.glob("*.png")))


if __name__ == "__main__":
    main()
