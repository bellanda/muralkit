"""One product per row, photo on the left: the densest mural that still reads without zoom."""

from collections.abc import Sequence
from typing import Final

from muralkit.blocks import (
    CONTENT_WIDTH,
    SlotCollector,
    amount_div,
    div,
    footer_block,
    header_block,
    marks,
    mural_root,
    number_mark,
    photo_block,
    text_div,
    text_lines,
)
from muralkit.document import Document
from muralkit.items import Header, MuralItem
from muralkit.photos import CENTER, Focus

ROW_PHOTO_SIZE: Final = (356, 226)
# From this width on the badge goes over the photo: the text column has no room left for it.
WIDE_PHOTO: Final = 440
PRICE_FONT: Final = 54
TEXT_PADDING: Final = 52
# What the chip of the badge may take from the line of the price.
CHIP_SPACE: Final = 250
# Names and lines at their longest and a one-line price still fit the 4,096 px limit.
ROWS_MAX_ITEMS: Final = 14


def product_row(
    item: MuralItem,
    slots: SlotCollector,
    focus: Focus,
    photo_size: tuple[int, int] = ROW_PHOTO_SIZE,
) -> str:
    is_wide = photo_size[0] >= WIDE_PHOTO
    overlay = marks(item, photo_size[0]) if is_wide else number_mark(item.number)
    picture = photo_block(item.photo, photo_size, slots, focus=focus, overlay=overlay)
    chip = "" if is_wide else text_div("chip", item.badge)
    room = CONTENT_WIDTH - photo_size[0] - TEXT_PADDING - (CHIP_SPACE if chip else 0)
    price = amount_div("price", item.price, room, PRICE_FONT) + chip
    body = text_div("title", item.title) + text_lines(item.lines) + div("price-line", price)
    return div("row", picture + div("row-text", body))


def product_rows(
    header: Header,
    items: Sequence[MuralItem],
    *,
    focus: Focus = CENTER,
    footer: str | None = None,
) -> Document:
    slots = SlotCollector()
    top = header_block(header, slots)
    rows = "".join(product_row(item, slots, focus) for item in items)
    return slots.document(mural_root(top, div("rows", rows), footer_block(footer)))
