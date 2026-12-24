"""One product on a fixed-size canvas: carousel card, feed post and story."""

from typing import Final

from muralkit.blocks import (
    LOGO_SIZE,
    BadgePlace,
    SlotCollector,
    amount_div,
    div,
    marks,
    photo_block,
    text_div,
    text_lines,
)
from muralkit.canvas import SQUARE, Canvas
from muralkit.document import Document
from muralkit.items import MuralItem
from muralkit.photos import CENTER, Focus

# Close to the 4:3 of a phone photo: a taller window would cut the sides off a car or a house.
PHOTO_RATIO: Final = 1.12
TEXT_HEIGHT: Final = 340
TEXT_WITH_FOOTER_HEIGHT: Final = 410
# Space over the text smaller than this goes to the photo; a story keeps it as breathing room,
# which is also where Instagram puts its own buttons.
MAX_STRETCH: Final = 200
PRICE_FONT: Final = 84
PRICE_ROOM: Final = 480
# The text box has a fixed height; more lines would push the title and the footer out of it.
MAX_LINES: Final = 2


def poster_photo_size(canvas: Canvas, text_height: int) -> tuple[int, int]:
    room = (canvas.height or canvas.width) - text_height
    natural = round(canvas.width / PHOTO_RATIO)
    return canvas.width, room if room - natural < MAX_STRETCH else natural


def product_poster(
    item: MuralItem,
    canvas: Canvas = SQUARE,
    *,
    logo: bytes | None = None,
    footer: str | None = None,
    focus: Focus = CENTER,
) -> Document:
    """Shows the first two `lines` of the item; `lines` that matter less go last."""
    slots = SlotCollector()
    text_height = TEXT_WITH_FOOTER_HEIGHT if footer else TEXT_HEIGHT
    size = poster_photo_size(canvas, text_height)
    corner = div("photo logo corner", slots.logo(logo, LOGO_SIZE)) if logo else ""
    # The logo takes the corner of the badge.
    overlay = corner + marks(item, size[0], BadgePlace.BOTTOM if logo else BadgePlace.TOP)
    picture = photo_block(item.photo, size, slots, focus=focus, overlay=overlay)
    description = text_div("title", item.title) + text_lines(item.lines[:MAX_LINES])
    price = amount_div("price", item.price, PRICE_ROOM, PRICE_FONT)
    line = div("poster-line", div("poster-title", description) + price)
    text_style = f"height:{text_height}px"
    body = div("poster-text", line + text_div("poster-footer", footer), text_style)
    return slots.document(div("poster", picture + body), canvas)
