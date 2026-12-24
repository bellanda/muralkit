"""Grid of cards, photo on top and text below: the default mural for a list of products."""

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
from muralkit.murals.rows import product_row
from muralkit.photos import CENTER, Focus

PAIR: Final = 2
PRICE_FONT: Final = 54
TEXT_PADDING: Final = 48
# Two columns, names and lines at their longest and a one-line price still fit the 4,096 px limit;
# see `split_evenly`.
GRID_MAX_ITEMS: Final = 10


def product_card(
    item: MuralItem, photo_size: tuple[int, int], slots: SlotCollector, focus: Focus
) -> str:
    width = photo_size[0]
    overlay = marks(item, width)
    picture = photo_block(item.photo, photo_size, slots, focus=focus, overlay=overlay)
    price = amount_div("price", item.price, width - TEXT_PADDING, PRICE_FONT)
    body = text_div("title", item.title) + text_lines(item.lines) + price
    return div("card", picture + div("card-text", body), f"width:{width}px")


def card_grid(
    items: Sequence[MuralItem],
    slots: SlotCollector,
    *,
    columns: int,
    photo_ratio: float,
    focus: Focus,
) -> str:
    """Three items in two columns would leave a hole, so the odd one out becomes a wide row."""
    width = column_width(columns)
    size = (width, round(width / photo_ratio))
    has_odd_one = columns == PAIR and len(items) % PAIR == 1
    in_cards = items[:-1] if has_odd_one else items
    cards = "".join(product_card(item, size, slots, focus) for item in in_cards)
    wide = product_row(items[-1], slots, focus, size) if has_odd_one else ""
    return div("cards", cards + wide)


def product_grid(
    header: Header,
    items: Sequence[MuralItem],
    *,
    columns: int = 2,
    photo_ratio: float = 16 / 9,
    focus: Focus = CENTER,
    footer: str | None = None,
) -> Document:
    slots = SlotCollector()
    top = header_block(header, slots)
    cards = card_grid(items, slots, columns=columns, photo_ratio=photo_ratio, focus=focus)
    return slots.document(mural_root(top, cards, footer_block(footer)))
