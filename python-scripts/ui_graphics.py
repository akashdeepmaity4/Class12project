"""Draw the rounded gold and black application frame."""
from __future__ import annotations
import os, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageTk
SCALE = 4
GOLD = "#e3a004"
INK = "#eeeeee"
BACKGROUND = "#eef0f4"
PANEL = "#b0b0b0"
def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    names = ("segoeprb.ttf", "segoeui.ttf") if bold else ("segoeui.ttf", "arial.ttf")
    for name in names:
        try:
            return ImageFont.truetype(str(fonts / name), size * SCALE)
        except OSError:
            continue
    return ImageFont.load_default(size=size * SCALE)
def render_screen(width: int, height: int, *, title: str, subtitle: str = "",
                  title_size: int = 30, subtitle_size: int = 12) -> ImageTk.PhotoImage:
    px = lambda value: value * SCALE
    image = Image.new("RGB", (px(width), px(height)), BACKGROUND)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(
        (px(round(width * .086)), px(17), px(round(width * .935)), px(height - 7)),
        radius=px(39), fill=PANEL, outline="#151515", width=px(5),
    )
    draw.rounded_rectangle(
        (px(round(width * .111)), px(33), px(round(width * .91)), px(height - 23)),
        radius=px(35), fill=INK, outline="#b0b0b0", width=px(2),
    )
    title_font = _font(title_size, True)
    while draw.textbbox((0, 0), title, font=title_font)[2] > width * SCALE * .76 and title_size > 14:
        title_size -= 1; title_font = _font(title_size, True)
    draw.text((px(width // 2), px(int(height * .17))), title, font=title_font, fill="#333333", anchor="mm")
    if subtitle:
        draw.multiline_text((px(width // 2), px(int(height * .27))), textwrap.fill(subtitle, width=max(24, width // 11)),
                            font=_font(subtitle_size), fill="#555555", anchor="mm", align="center", spacing=px(3))
    image = image.resize((width, height), Image.Resampling.LANCZOS)
    return ImageTk.PhotoImage(image)
