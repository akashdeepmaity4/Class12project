"""Draw the rounded gold and black application frame."""
from __future__ import annotations
import os, sys, sysconfig, textwrap
from pathlib import Path


def _vendor_is_compatible() -> bool:
    """Only use bundled binaries built for this interpreter and platform."""
    binaries = list(_VENDOR.rglob("*.pyd"))
    if not binaries:
        return True
    tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
    platform = sysconfig.get_platform().replace("-", "_").replace(".", "_")
    suffix = f".{tag}-{platform}.pyd"
    return all(binary.name.endswith(suffix) for binary in binaries)


# Use the packages bundled next to this project so the app runs without pip installs.
_VENDOR = Path(__file__).resolve().parent.parent / "vendor"
if _VENDOR.is_dir() and _vendor_is_compatible():
    sys.path.insert(0, str(_VENDOR))
from PIL import Image, ImageDraw, ImageFont, ImageTk
SCALE = 4
GOLD = "#e3a004"
INK = "#eeeeee"
BACKGROUND = "#eef0f4"
PANEL = "#b0b0b0"
def _font_directories() -> list[Path]:
    """Return the usual font locations for the current operating system."""
    if sys.platform == "win32":
        windows = os.environ.get("WINDIR") or os.environ.get("SystemRoot")
        return [Path(windows) / "Fonts"] if windows else []
    if sys.platform == "darwin":
        return [Path("/System/Library/Fonts"), Path("/Library/Fonts"), Path.home() / "Library" / "Fonts"]
    return [
        Path.home() / ".fonts",
        Path.home() / ".local" / "share" / "fonts",
        Path("/usr/local/share/fonts"),
        Path("/usr/share/fonts"),
    ]


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    names = ("segoeprb.ttf", "segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else (
        "segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"
    )
    for directory in _font_directories():
        for name in names:
            for candidate in (
                directory / name,
                directory / "truetype" / name,
                directory / "truetype" / "dejavu" / name,
                directory / "truetype" / "liberation" / name,
            ):
                try:
                    return ImageFont.truetype(str(candidate), size * SCALE)
                except OSError:
                    continue
    try:
        return ImageFont.load_default(size=size * SCALE)
    except TypeError:
        return ImageFont.load_default()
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
