"""One product large, the others in a grid below: a suggestion with alternatives."""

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
    photo_block,
    text_div,
    text_lines,
)
from muralkit.document import Document
from muralkit.items import Header, MuralItem
from muralkit.murals.grid import card_grid
from muralkit.photos import CENTER, Focus

HERO_PHOTO_SIZE: Final = (CONTENT_WIDTH, 620)
CARD_PHOTO_RATIO: Final = 16 / 9
PRICE_FONT: Final = 72
PRICE_ROOM: Final = 440


def hero_card(item: MuralItem, slots: SlotCollector, focus: Focus) -> str:
    overlay = marks(item, CONTENT_WIDTH)
    picture = photo_block(item.photo, HERO_PHOTO_SIZE, slots, focus=focus, overlay=overlay)
    description = div("hero-title", text_div("title", item.title) + text_lines(item.lines))
    price = amount_div("price", item.price, PRICE_ROOM, PRICE_FONT)
    return div("card hero", picture + div("hero-text", description + price))


def product_spotlight(
    header: Header,
    hero: MuralItem,
    others: Sequence[MuralItem] = (),
    *,
    focus: Focus = CENTER,
    footer: str | None = None,
) -> Document:
    slots = SlotCollector()
    top = header_block(header, slots)
    main = hero_card(hero, slots, focus)
    cards = card_grid(others, slots, columns=2, photo_ratio=CARD_PHOTO_RATIO, focus=focus)
    return slots.document(mural_root(top, main, cards if others else "", footer_block(footer)))
