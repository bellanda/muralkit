"""A mural put together from sections: for content that none of the ready-made ones describes, such
as a quote with two lists or a check-list with facts and photos."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from muralkit.blocks import (
    SlotCollector,
    div,
    fact_row,
    fact_tiles,
    footer_block,
    header_block,
    mural_root,
    text_div,
)
from muralkit.document import Document
from muralkit.items import Fact, Header, MuralItem
from muralkit.murals.grid import card_grid
from muralkit.photos import CENTER, Focus

TWO_COLUMNS: Final = 2
WIDE_PHOTO: Final = 16 / 9


@dataclass(frozen=True)
class Highlight:
    """The one thing to remember, such as "R$ 1.200,00", on the accent color."""

    value: str
    note: str | None = None


@dataclass(frozen=True)
class FactList:
    """One fact per line. `title` and `total` make a heading: "Peças" and "R$ 860,00"."""

    facts: Sequence[Fact]
    title: str | None = None
    total: str | None = None


@dataclass(frozen=True)
class FactTiles:
    """Label over value in two columns: half the height of a `FactList`, for short values."""

    facts: Sequence[Fact]


@dataclass(frozen=True)
class CardGrid:
    items: Sequence[MuralItem]
    columns: int = TWO_COLUMNS
    photo_ratio: float = WIDE_PHOTO
    focus: Focus = CENTER


Section = Highlight | FactList | FactTiles | CardGrid


def highlight_block(value: str | None, note: str | None) -> str:
    body = text_div("highlight-value", value) + text_div("highlight-note", note)
    return div("highlight", body) if body else ""


def fact_list(section: FactList) -> str:
    heading = text_div("title", section.title) + text_div("fact-value", section.total)
    rows = (div("fact", heading) if heading else "") + "".join(map(fact_row, section.facts))
    return div("panel facts", rows) if rows else ""


def card_section(section: CardGrid, slots: SlotCollector) -> str:
    if not section.items:
        return ""
    return card_grid(
        section.items,
        slots,
        columns=section.columns,
        photo_ratio=section.photo_ratio,
        focus=section.focus,
    )


def section_block(section: Section, slots: SlotCollector) -> str:
    match section:
        case Highlight(value, note):
            return highlight_block(value, note)
        case FactList():
            return fact_list(section)
        case FactTiles(facts):
            return fact_tiles(tuple(facts))
        case CardGrid():
            return card_section(section, slots)


def composed(header: Header, sections: Sequence[Section], *, footer: str | None = None) -> Document:
    """The sections in the order given; an empty one takes no space."""
    slots = SlotCollector()
    top = header_block(header, slots)
    blocks = [section_block(section, slots) for section in sections]
    return slots.document(mural_root(top, *blocks, footer_block(footer)))
