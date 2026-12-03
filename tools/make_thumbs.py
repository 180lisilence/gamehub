"""
为内置游戏生成 CRT 终端风封面缩略图（纯 PIL，无外部素材）。
运行：python tools/make_thumbs.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
GAMES = ROOT / "games"

W, H = 480, 300
BG = (10, 14, 10)
GREEN = (51, 255, 51)
GREEN_DIM = (26, 143, 26)
GREEN_BRIGHT = (170, 255, 170)
AMBER = (255, 176, 0)
TEXT = (200, 255, 200)


def _font(size: int) -> ImageFont.FreeTypeFont:
    for name in ("consola.ttf", "cour.ttf", "DejaVuSansMono.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _scanlines(img: Image.Image) -> None:
    draw = ImageDraw.Draw(img)
    for y in range(0, H, 3):
        draw.line([(0, y), (W, y)], fill=(0, 0, 0, 60))


def thumb_2048() -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    cells = [[2, 4, 8, 16], [32, 64, 128, 256], [512, 1024, 2048, 2], [4, 8, 16, 32]]
    colors = {
        2: (26, 58, 26), 4: (26, 90, 26), 8: (42, 138, 42), 16: (58, 170, 58),
        32: (74, 202, 74), 64: (106, 234, 106), 128: AMBER, 256: (255, 204, 51),
        512: (255, 221, 85), 1024: (255, 238, 136), 2048: (255, 255, 0),
    }
    margin, gap = 30, 8
    board_w = W - margin * 2
    cell = (board_w - gap * 3) // 4
    for r in range(4):
        for c in range(4):
            v = cells[r][c]
            x = margin + c * (cell + gap)
            y = 30 + r * (cell + gap)
            d.rectangle([x, y, x + cell, y + cell], fill=colors[v], outline=GREEN_DIM)
            fg = (0, 0, 0) if v >= 128 else TEXT
            f = _font(26 if v < 100 else 20)
            d.text((x + cell / 2, y + cell / 2), str(v), font=f, fill=fg, anchor="mm")
    d.text((W / 2, H - 28), "2048", font=_font(24), fill=GREEN_BRIGHT, anchor="mm")
    _scanlines(img)
    return img


def thumb_snake() -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    N, S = 20, 13
    ox, oy = (W - N * S) // 2, 30
    snake = [(10, 10), (9, 10), (8, 10), (7, 10), (6, 10)]
    food = (14, 6)
    d.rectangle([ox, oy, ox + N * S, oy + N * S], outline=GREEN_DIM)
    d.rectangle([ox + food[0] * S, oy + food[1] * S,
                 ox + (food[0] + 1) * S - 1, oy + (food[1] + 1) * S - 1], fill=AMBER)
    for i, (x, y) in enumerate(snake):
        d.rectangle([ox + x * S, oy + y * S, ox + (x + 1) * S - 1, oy + (y + 1) * S - 1],
                    fill=GREEN_BRIGHT if i == 0 else GREEN)
    d.text((W / 2, H - 28), "贪吃蛇 SNAKE", font=_font(22), fill=GREEN_BRIGHT, anchor="mm")
    _scanlines(img)
    return img


def main() -> None:
    targets = {
        "2048": (thumb_2048(), "thumb.png"),
        "snake": (thumb_snake(), "thumb.png"),
    }
    for game_id, (img, name) in targets.items():
        out = GAMES / game_id / name
        img.save(out, "PNG")
        print(f"[ok] {out}")


if __name__ == "__main__":
    main()
