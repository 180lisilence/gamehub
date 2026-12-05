"""
为内置游戏生成 CRT 终端风封面缩略图（纯 PIL，无外部素材）。
运行：python tools/make_thumbs.py

遍历 games/ 下所有含 manifest.json 的目录；2048/snake 用定制绘制，其余走通用面板。
"""
import json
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
    # 优先带 CJK 字形的字体，避免封面中文标题显示成缺字方框
    for name in ("msyh.ttc", "simhei.ttf", "consola.ttf", "cour.ttf", "DejaVuSansMono.ttf"):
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


def generic_thumb(title: str, glyph: str, accent: tuple[int, int, int]) -> Image.Image:
    """通用 CRT 面板：标题 + 符号徽标，用于内置小游戏封面。"""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([24, 24, W - 24, H - 24], outline=GREEN_DIM)
    f_big = _font(44)
    f_small = _font(22)
    d.text((W / 2, 110), glyph, font=f_big, fill=accent, anchor="mm")
    d.text((W / 2, 210), title, font=f_small, fill=GREEN_BRIGHT, anchor="mm")
    _scanlines(img)
    return img


def main() -> None:
    bespoke = {"2048": thumb_2048(), "snake": thumb_snake()}
    accents = [GREEN, AMBER, GREEN_BRIGHT]
    for folder in sorted(GAMES.iterdir()):
        if not folder.is_dir() or folder.name.startswith(("_", ".")):
            continue
        manifest = folder / "manifest.json"
        if not manifest.exists():
            continue
        meta = json.loads(manifest.read_text(encoding="utf-8"))
        gid = meta.get("id", folder.name)
        title = meta.get("title", gid)
        if gid in bespoke:
            img = bespoke[gid]
        else:
            accent = accents[abs(hash(gid)) % len(accents)]
            img = generic_thumb(title, "◆", accent)
        out = folder / "thumb.png"
        img.save(out, "PNG")
        print(f"[ok] {out}")


if __name__ == "__main__":
    main()
