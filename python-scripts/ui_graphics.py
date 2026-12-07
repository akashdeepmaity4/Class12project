from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageTk

SCALE = 3
BG = "#121212"
SURFACE = "#242424"
SURFACE_LIGHT = "#1b1b1b"
ACCENT = "#fffdde"
ACCENT_DARK = "#275bef"
TEXT = "#ededed"
MUTED = "#a6a6a6"
STROKE = "#383838"


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
	fonts_dir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
	for filename in (("seguisb.ttf", "segoeui.ttf") if bold else ("segoeui.ttf", "arial.ttf")):
		try:
			return ImageFont.truetype(str(fonts_dir / filename), size * SCALE)
		except OSError:
			pass
	return ImageFont.load_default(size=size * SCALE)


def render_artwork(
	width: int,
	height: int,
	*,
	title: str,
	subtitle: str = "",
	buttons: tuple[dict[str, Any], ...] = (),
	title_y: int | None = None,
	subtitle_y: int | None = None,
	title_size: int = 39,
	title_font: str = "display",
	footer: str = "",
) -> Image.Image:
	w, h = width * SCALE, height * SCALE
	image = Image.new("RGB", (w, h), BG)
	draw = ImageDraw.Draw(image)
	px = lambda n: int(n * SCALE)

	# Quiet technical grid and ambient corner light give the screens depth.
	for x in range(0, w, px(28)):
		draw.line((x, 0, x, h), fill="#151515", width=1)
	for y in range(0, h, px(28)):
		draw.line((0, y, w, y), fill="#151515", width=1)
	draw.ellipse((px(width - 168), px(-112), px(width + 80), px(124)), fill="#292929")
	draw.ellipse((px(-105), px(height - 164), px(120), px(height + 70)), fill="#1d1d1d")

	# Main app surface and top bar.
	margin = max(22, round(width * .055))
	draw.rounded_rectangle((px(margin), px(18), px(width - margin), px(height - 16)),
	                       radius=px(25), fill=SURFACE, outline=STROKE, width=px(1))
	draw.rounded_rectangle((px(margin + 1), px(19), px(width - margin - 1), px(75)),
	                       radius=px(24), fill="#1c1c1c")
	draw.rectangle((px(margin + 1), px(49), px(width - margin - 1), px(76)), fill="#1c1c1c")
	draw.rounded_rectangle((px(margin + 19), px(34), px(margin + 43), px(58)),
	                       radius=px(8), fill="#275bef")
	# Small structured-data mark.
	for yy in (39, 45, 51):
		draw.rounded_rectangle((px(margin + 25), px(yy), px(margin + 37), px(yy + 2)),
	                       radius=px(1), fill="#121212")
	draw.text((px(margin + 53), px(46)), "TEXT / RELATION", font=_font(10, True),
	          fill=TEXT, anchor="lm")
	draw.text((px(width - margin - 19), px(46)), "DESKTOP WORKSPACE", font=_font(8, True),
	          fill=MUTED, anchor="rm")

	center = width // 2
	top = title_y if title_y is not None else int(height * .21)
	st = subtitle_y if subtitle_y is not None else int(height * .34)
	draw.rounded_rectangle((px(center - 24), px(top - 37), px(center + 24), px(top - 33)),
	                       radius=px(2), fill=ACCENT)
	draw.text((px(center), px(top)), title, font=_font(title_size, True), fill=TEXT, anchor="mm")
	if subtitle:
		draw.text((px(center), px(st)), subtitle, font=_font(11), fill=MUTED, anchor="mm")

	for button in buttons:
		x1, y1, x2, y2 = button["bounds"]
		box = (px(x1), px(y1), px(x2), px(y2))
		fill = button.get("fill", ACCENT_DARK)
		# Layered button shadow and crisp edge.
		draw.rounded_rectangle((box[0], box[1] + px(3), box[2], box[3] + px(3)),
		                       radius=px(13), fill="#101010")
		draw.rounded_rectangle(box, radius=px(13), fill=fill, outline="#fffdde", width=px(1))
		label = button.get("label", "")
		if label:
			draw.text((px(button.get("label_x", (x1 + x2) // 2)), px((y1 + y2) // 2)),
			          label, font=_font(button.get("font_size", 14), True),
			          fill="#ffffff" if fill == ACCENT_DARK else "#121212", anchor="mm")
		icon = button.get("icon")
		if icon == "chat":
			cx, cy = x2 - 34, (y1 + y2) // 2
			draw.rounded_rectangle((px(cx - 10), px(cy - 8), px(cx + 10), px(cy + 6)),
			                       radius=px(5), outline="#071820", width=px(2))
			draw.line((px(cx - 5), px(cy + 5), px(cx - 9), px(cy + 10), px(cx + 1), px(cy + 5)),
			          fill="#071820", width=px(2))
		elif icon == "file":
			cx, cy = x2 - 34, (y1 + y2) // 2
			draw.rounded_rectangle((px(cx - 8), px(cy - 11), px(cx + 8), px(cy + 11)),
			                       radius=px(2), outline="#071820", width=px(2))
			for yy in (-4, 1, 6):
				draw.line((px(cx - 4), px(cy + yy), px(cx + 4), px(cy + yy)),
				          fill="#071820", width=px(1))

	if footer:
		draw.text((px(center), px(height - 40)), footer, font=_font(9), fill=MUTED, anchor="mm")
	# Subtle bottom progress rail is decorative and consistent across stages.
	draw.rounded_rectangle((px(margin + 20), px(height - 29), px(width - margin - 20), px(height - 27)),
	                       radius=px(1), fill="#26364d")
	image = image.resize((width, height), Image.Resampling.LANCZOS)
	return image


def render_screen(width: int, height: int, **options: Any) -> ImageTk.PhotoImage:
	return ImageTk.PhotoImage(render_artwork(width, height, **options))
