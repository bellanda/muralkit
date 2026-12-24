"""Before and after of the same subject, stacked so each photo keeps the full width."""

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
)
from muralkit.document import Document
from muralkit.items import Fact, Header
from muralkit.photos import CENTER, Focus

STAGE_PHOTO_SIZE: Final = (CONTENT_WIDTH, 600)
BEFORE_LABEL: Final = "Antes"
AFTER_LABEL: Final = "Depois"


def before_after(
    header: Header,
    before: bytes,
    after: bytes,
    facts: Sequence[Fact] = (),
    *,
    focus: Focus = CENTER,
    footer: str | None = None,
) -> Document:
    slots = SlotCollector()
    top = header_block(header, slots)
    stages = "".join(
        photo_block(
            photo,
            STAGE_PHOTO_SIZE,
            slots,
            focus=focus,
            overlay=div("stage", label),
            class_name="photo rounded",
        )
        for photo, label in ((before, BEFORE_LABEL), (after, AFTER_LABEL))
    )
    return slots.document(
        mural_root(top, div("rows", stages), fact_rows(tuple(facts)), footer_block(footer))
    )
