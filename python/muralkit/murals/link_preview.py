"""Picture of a page for link previews (`og:image`): photo, title and one line of text."""

from typing import Final

from muralkit.blocks import (
    LOGO_SIZE,
    BadgePlace,
    SlotCollector,
    badge_mark,
    div,
    photo_block,
    text_div,
)
from muralkit.canvas import LINK_PREVIEW
from muralkit.document import Document
from muralkit.items import Header
from muralkit.photos import CENTER, Focus

TEXT_HEIGHT: Final = 236
PHOTO_SIZE: Final = (LINK_PREVIEW.width, (LINK_PREVIEW.height or 0) - TEXT_HEIGHT)


def link_preview(
    header: Header, photo: bytes, *, badge: str | None = None, focus: Focus = CENTER
) -> Document:
    """Render on `LINK_PREVIEW`. The text stays off the photo because banners carry text of their
    own, and it is large because a chat shows this image about 330 points wide."""
    slots = SlotCollector()
    overlay = badge_mark(badge, PHOTO_SIZE[0], BadgePlace.TOP)
    picture = photo_block(photo, PHOTO_SIZE, slots, focus=focus, overlay=overlay)
    words = text_div("title", header.title) + text_div("line", header.subtitle)
    logo = div("photo logo", slots.logo(header.logo, LOGO_SIZE)) if header.logo else ""
    strip = div("link-text", div("link-title", words) + logo, f"height:{TEXT_HEIGHT}px")
    return slots.document(div("link", picture + strip), LINK_PREVIEW)
