"""One subject with its facts: visit confirmed, order received, event ticket."""

from collections.abc import Sequence
from typing import Final

from muralkit.blocks import (
    CONTENT_WIDTH,
    SlotCollector,
    div,
    fact_rows,
    footer_block,
    header_block,
    mural_root,
    photo_block,
    text_div,
)
from muralkit.document import Document
from muralkit.items import Fact, Header
from muralkit.photos import CENTER, Focus

NOTICE_PHOTO_SIZE: Final = (CONTENT_WIDTH, 560)


def notice(
    header: Header,
    facts: Sequence[Fact],
    *,
    highlight: str | None = None,
    highlight_note: str | None = None,
    photo: bytes | None = None,
    focus: Focus = CENTER,
    footer: str | None = None,
) -> Document:
    """`highlight` is the one thing to remember, such as "Sábado, 10h30"."""
    slots = SlotCollector()
    top = header_block(header, slots)
    picture = photo_block(photo, NOTICE_PHOTO_SIZE, slots, focus=focus, class_name="photo rounded")
    body = text_div("highlight-value", highlight) + text_div("highlight-note", highlight_note)
    return slots.document(
        mural_root(
            top,
            div("highlight", body) if body else "",
            picture if photo else "",
            fact_rows(tuple(facts)),
            footer_block(footer),
        )
    )
