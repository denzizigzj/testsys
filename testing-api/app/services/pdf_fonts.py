"""Register a Cyrillic-capable TTF font for ReportLab PDF generation."""

from __future__ import annotations

from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

FONT_REGULAR = "AuditCyrillic"
FONT_BOLD = "AuditCyrillic-Bold"

_registered = False

# (regular TTF, bold TTF) — first match wins
_FONT_PAIRS: list[tuple[Path, Path]] = [
    (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ),
    (
        Path("/usr/share/fonts/TTF/DejaVuSans.ttf"),
        Path("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
    ),
    (
        Path(__file__).resolve().parent.parent / "static" / "fonts" / "DejaVuSans.ttf",
        Path(__file__).resolve().parent.parent / "static" / "fonts" / "DejaVuSans-Bold.ttf",
    ),
    (
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf"),
    ),
    (
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/segoeuib.ttf"),
    ),
]


def _register_pair(regular: Path, bold: Path) -> None:
    global _registered
    pdfmetrics.registerFont(TTFont(FONT_REGULAR, str(regular)))
    pdfmetrics.registerFont(TTFont(FONT_BOLD, str(bold)))
    _registered = True


def ensure_pdf_fonts() -> tuple[str, str]:
    """Register fonts once; return (regular_name, bold_name)."""
    global _registered
    if _registered:
        return FONT_REGULAR, FONT_BOLD

    for regular, bold in _FONT_PAIRS:
        if regular.is_file() and bold.is_file():
            _register_pair(regular, bold)
            return FONT_REGULAR, FONT_BOLD

    raise RuntimeError(
        "Не найден шрифт с поддержкой кириллицы для PDF. "
        "В Docker: apt install fonts-dejavu-core. "
        "Локально: положите DejaVuSans.ttf в app/static/fonts/."
    )
