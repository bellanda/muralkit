"""Output formats: every size is in design pixels, `scale` multiplies them on the final file."""

from dataclasses import dataclass, replace
from math import floor
from typing import Final

# WhatsApp Cloud API, "Media" page: 5 MB per image, "images over 4,096 pixels on an edge are
# rejected". Instagram takes 8 MB, so a file that passes here passes everywhere.
MAX_FILE_BYTES: Final = 5 * 1024 * 1024
MAX_SIDE_PX: Final = 4096

DESIGN_WIDTH: Final = 1080
HD_SCALE: Final = 2.0
# Steps keep the output to a few predictable sizes.
SCALE_STEP: Final = 0.25
# The layout is measured at 1x; rounding of text at another scale may add a few pixels.
SIDE_MARGIN_PX: Final = 16


@dataclass(frozen=True)
class Canvas:
    """`height=None` lets the content decide, which is what a chat mural wants."""

    width: int = DESIGN_WIDTH
    height: int | None = None
    scale: float = 1.0

    def hd(self) -> "Canvas":
        """Same design with up to 4x the pixels, for a customer who pinches to zoom.

        A long mural gets the largest scale that still fits `MAX_SIDE_PX`.
        """
        return replace(self, scale=HD_SCALE)

    def fitted_to(self, design_height: int) -> "Canvas":
        """Scale lowered until the longest side respects the Meta limit, never under 1."""
        steps = floor((MAX_SIDE_PX - SIDE_MARGIN_PX) / max(design_height, self.width) / SCALE_STEP)
        return replace(self, scale=max(1.0, min(self.scale, steps * SCALE_STEP)))


CHAT: Final = Canvas()
SQUARE: Final = Canvas(height=1080)
PORTRAIT: Final = Canvas(height=1350)
STORY: Final = Canvas(height=1920)
# The size link previews are cropped to (`og:image`); the only canvas with another width.
LINK_PREVIEW: Final = Canvas(width=1200, height=630)
