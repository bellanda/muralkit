"""Visual identity of a mural: neutral surfaces plus ONE accent color, taken from the store."""

import re
from dataclasses import dataclass, fields, replace
from typing import Final

from muralkit.engine import FONT_FAMILIES

HEX_COLOR: Final = re.compile(r"#[0-9a-fA-F]{6}")
WHITE: Final = "#ffffff"
NEAR_BLACK: Final = "#0d0d0f"
# WCAG AA for normal text.
MIN_CONTRAST: Final = 4.5


def linear_channel(value: int) -> float:
    share = value / 255
    return share / 12.92 if share <= 0.04045 else ((share + 0.055) / 1.055) ** 2.4


def luminance(color: str) -> float:
    red, green, blue = (linear_channel(int(color[i : i + 2], 16)) for i in (1, 3, 5))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(first: str, second: str) -> float:
    darker, lighter = sorted((luminance(first), luminance(second)))
    return (lighter + 0.05) / (darker + 0.05)


def readable_on(background: str) -> str:
    """White whenever it is legible, dark text on a light brand color such as yellow."""
    return WHITE if contrast_ratio(WHITE, background) >= MIN_CONTRAST else NEAR_BLACK


@dataclass(frozen=True)
class Theme:
    """Colors are `#rrggbb` and nothing else: they go into the stylesheet, and the accent usually
    comes from a tenant's settings."""

    background: str
    surface: str
    ink: str
    muted: str
    line: str
    accent: str
    on_accent: str
    font: str = "Geist"

    def __post_init__(self) -> None:
        for name in (field.name for field in fields(self) if field.name != "font"):
            if not HEX_COLOR.fullmatch(getattr(self, name)):
                raise ValueError(f"{name} must look like #1a2b3c, received {getattr(self, name)!r}")
        if self.font not in FONT_FAMILIES:
            raise ValueError(f"font must be one of {sorted(FONT_FAMILIES)}, received {self.font!r}")

    def with_accent(self, accent: str) -> "Theme":
        """The color of the text over the accent follows from its brightness."""
        on_accent = readable_on(accent) if HEX_COLOR.fullmatch(accent) else WHITE
        return replace(self, accent=accent, on_accent=on_accent)

    def with_font(self, font: str) -> "Theme":
        return replace(self, font=font)

    def css_variables(self) -> str:
        return (
            f":root{{--bg:{self.background};--surface:{self.surface};--ink:{self.ink};"
            f"--muted:{self.muted};--line:{self.line};--accent:{self.accent};"
            f"--on-accent:{self.on_accent};--font:'{self.font}'}}"
        )


LIGHT: Final = Theme(
    background="#f4f4f2",
    surface="#ffffff",
    ink="#141414",
    muted="#5f5f5c",
    line="#e2e2de",
    accent="#141414",
    on_accent=WHITE,
)
DARK: Final = Theme(
    background="#0d0d0f",
    surface="#1a1a1d",
    ink="#f5f5f4",
    muted="#a9a9ad",
    line="#2c2c30",
    accent="#f5f5f4",
    on_accent=NEAR_BLACK,
)
