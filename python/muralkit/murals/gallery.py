"""One product in depth: its photos and facts in one image, instead of a dozen loose photos."""

from collections.abc import Sequence
from typing import Final

from muralkit.blocks import (
    CONTENT_WIDTH,
    SlotCollector,
    amount_div,
    column_width,
    div,
    fact_tiles,
    footer_block,
    header_block,
    marks,
    mural_root,
    photo_block,
)
from muralkit.document import Document
from muralkit.items import Fact, Header, MuralItem
from muralkit.photos import CENTER, Focus

COVER_SIZE: Final = (CONTENT_WIDTH, 700)
PHOTO_RATIO: Final = 4 / 3
PRICE_FONT: Final = 96
PRICE_ROOM: Final = CONTENT_WIDTH - 16


def photo_mosaic(photos: Sequence[bytes], columns: int, slots: SlotCollector) -> str:
    """An odd photo out takes the full width, so the mosaic never ends in a hole."""
    width = column_width(columns)
    size = (width, round(width / PHOTO_RATIO))
    leftover = len(photos) % columns
    whole_rows = photos[: len(photos) - leftover]
    cells = [photo_block(photo, size, slots) for photo in whole_rows]
    if leftover:
        wide = column_width(leftover)
        wide_size = (wide, round(wide / PHOTO_RATIO) if leftover > 1 else COVER_SIZE[1])
        cells += [photo_block(photo, wide_size, slots) for photo in photos[-leftover:]]
    return div("mosaic", "".join(cells))


def product_gallery(
    item: MuralItem,
    photos: Sequence[bytes],
    facts: Sequence[Fact] = (),
    *,
    logo: bytes | None = None,
    columns: int = 2,
    focus: Focus = CENTER,
    footer: str | None = None,
) -> Document:
    """`item.photo` is the cover; `photos` are the others."""
    slots = SlotCollector()
    top = header_block(Header(item.title, " · ".join(item.lines), logo), slots)
    cover = photo_block(
        item.photo, COVER_SIZE, slots, focus=focus, overlay=marks(item, CONTENT_WIDTH)
    )
    price = amount_div("price big-price", item.price, PRICE_ROOM, PRICE_FONT)
    mosaic = photo_mosaic(photos, columns, slots) if photos else ""
    return slots.document(
        mural_root(top, cover, price, fact_tiles(tuple(facts)), mosaic, footer_block(footer))
    )


def photo_sheet(
    header: Header,
    photos: Sequence[bytes],
    *,
    columns: int = 2,
    footer: str | None = None,
) -> Document:
    """Photos only: the second image of a product with many of them."""
    slots = SlotCollector()
    top = header_block(header, slots)
    return slots.document(
        mural_root(top, photo_mosaic(photos, columns, slots), footer_block(footer))
    )
