"""The process-wide engine: fonts, base stylesheet and glyph cache, shared by every render."""

from functools import cache, lru_cache
from html import escape
from importlib.resources import files
from threading import Lock
from typing import Final

from muralkit._native import Pixels, Renderer

ASSETS: Final = files("muralkit") / "assets"
FONT_FILES: Final = (
    ("Geist", "geist-latin-wght-normal.woff2"),
    ("Geist", "geist-latin-ext-wght-normal.woff2"),
    ("Manrope", "manrope-latin-wght-normal.woff2"),
    ("Manrope", "manrope-latin-ext-wght-normal.woff2"),
)
FONT_FAMILIES: Final = frozenset(family for family, _ in FONT_FILES)
# Glyphs and shapes only: photos arrive already cropped and are never reused by the engine.
NATIVE_CACHE_BYTES: Final = 32 * 1024 * 1024
KNOWN_CHARACTERS: Final = 4096
PROBE_WIDTH: Final = 200

RENDERER_LOCK: Final = Lock()


@cache
def build_renderer() -> Renderer:
    fonts = [(family, (ASSETS / "fonts" / name).read_bytes()) for family, name in FONT_FILES]
    return Renderer(fonts, NATIVE_CACHE_BYTES)


def shared_renderer() -> Renderer:
    """One per process: it owns the parsed fonts and the glyph cache, and is thread-safe.

    The lock is for the first call: `cache` alone lets simultaneous threads build one each.
    """
    with RENDERER_LOCK:
        return build_renderer()


@cache
def base_css() -> str:
    return (ASSETS / "mural.css").read_text(encoding="utf-8")


@cache
def transparent_pixel() -> Pixels:
    return Pixels(bytes(4), 1, 1, opaque=False)


@lru_cache(maxsize=KNOWN_CHARACTERS)
def has_glyph(character: str) -> bool:
    """Whether a bundled font draws it; otherwise it would show up as an empty box."""
    if character.isascii():
        return True
    return not shared_renderer().missing_characters(
        f"<div>{escape(character)}</div>", "", PROBE_WIDTH
    )
