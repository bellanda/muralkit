"""Photo tiles with the text over the picture: more photo, less reading than the card grid."""

from collections.abc import Sequence
from typing import Final

from muralkit.blocks import (
    SlotCollector,
    amount_div,
    column_width,
    div,
    footer_block,
    header_block,
    marks,
    mural_root,
    photo_block,
    text_div,
    text_lines,
)
from muralkit.document import Document
from muralkit.items import Header, MuralItem
from muralkit.photos import CENTER, Focus

# A third column leaves no room for the text, the number and the badge over the same photo.
COLUMNS: Final = 2
PRICE_FONT: Final = 54
TEXT_PADDING: Final = 48


def photo_tile(item: MuralItem, size: tuple[int, int], slots: SlotCollector, focus: Focus) -> str:
    caption = text_div("title", item.title) + text_lines(item.lines)
    price = amount_div("price", item.price, size[0] - TEXT_PADDING, PRICE_FONT)
    overlay = div("shade", "") + div("tile-text", caption + price) + marks(item, size[0])
    return photo_block(
        item.photo, size, slots, focus=focus, overlay=overlay, class_name="photo tile"
    )


def product_tiles(
    header: Header,
    items: Sequence[MuralItem],
    *,
    photo_ratio: float = 1.0,
    focus: Focus = CENTER,
    footer: str | None = None,
) -> Document:
    slots = SlotCollector()
    top = header_block(header, slots)
    width = column_width(COLUMNS)
    size = (width, round(width / photo_ratio))
    tiles = "".join(photo_tile(item, size, slots, focus) for item in items)
    return slots.document(mural_root(top, div("cards", tiles), footer_block(footer)))
