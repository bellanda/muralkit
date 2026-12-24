"""Legibility rules of the base sheet and the themes."""

import re

import pytest
from muralkit import DARK, LIGHT, Theme
from muralkit.engine import base_css

MIN_FONT_PX = 34
# WCAG AA for normal text.
MIN_CONTRAST = 4.5
TEXT_PAIRS = (
    ("ink", "surface"),
    ("ink", "background"),
    ("muted", "surface"),
    ("muted", "background"),
    ("on_accent", "accent"),
)


def linear_channel(value: int) -> float:
    share = value / 255
    return share / 12.92 if share <= 0.04045 else ((share + 0.055) / 1.055) ** 2.4


def luminance(color: str) -> float:
    red, green, blue = (linear_channel(int(color[i : i + 2], 16)) for i in (1, 3, 5))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first: str, second: str) -> float:
    darker, lighter = sorted((luminance(first), luminance(second)))
    return (lighter + 0.05) / (darker + 0.05)


def test_no_font_is_smaller_than_the_minimum() -> None:
    css = re.sub(r"/\*.*?\*/", "", base_css(), flags=re.DOTALL)

    sizes = re.findall(r"font-size:\s*([^;}]+)", css)

    assert sizes and not re.search(r"\bfont:", css)
    assert all(size.strip().endswith("px") for size in sizes), sizes
    assert min(float(size.strip().removesuffix("px")) for size in sizes) >= MIN_FONT_PX


@pytest.mark.parametrize("theme", [LIGHT, DARK], ids=["light", "dark"])
@pytest.mark.parametrize(("text_color", "behind"), TEXT_PAIRS)
def test_text_contrast(theme: Theme, text_color: str, behind: str) -> None:
    ratio = contrast(getattr(theme, text_color), getattr(theme, behind))

    assert ratio >= MIN_CONTRAST, f"{text_color} on {behind}: {ratio:.2f}"


@pytest.mark.parametrize(
    ("accent", "on_accent"),
    [
        ("#c4202e", "#ffffff"),
        ("#ffeb3b", "#0d0d0f"),
        ("#00c688", "#0d0d0f"),
        ("#141414", "#ffffff"),
    ],
)
def test_text_over_the_accent_is_always_legible(accent: str, on_accent: str) -> None:
    theme = LIGHT.with_accent(accent)

    assert theme.on_accent == on_accent
    assert contrast(theme.accent, theme.on_accent) >= MIN_CONTRAST


@pytest.mark.parametrize("accent", ["red}.price{display:none", "c4202e", "#fff", "#c4202e;", ""])
def test_accent_that_is_not_a_color_never_reaches_the_stylesheet(accent: str) -> None:
    with pytest.raises(ValueError, match="accent must look like"):
        LIGHT.with_accent(accent)


def test_unknown_font_is_refused() -> None:
    with pytest.raises(ValueError, match="font must be one of"):
        LIGHT.with_font("Comic Sans")
