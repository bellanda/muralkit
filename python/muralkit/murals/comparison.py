"""Two or three products side by side, one line per attribute, the better value in bold."""

from collections.abc import Sequence
from dataclasses import dataclass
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
    text,
    text_div,
)
from muralkit.document import Document
from muralkit.items import Header, MuralItem
from muralkit.photos import CENTER, Focus

PRICE_FONT: Final = 54
# A fourth column would not fit a price.
MIN_PRODUCTS: Final = 2
MAX_PRODUCTS: Final = 3
UNKNOWN_VALUE: Final = "–"


@dataclass(frozen=True)
class ComparisonLine:
    """`best` is the index of the value to highlight; `None` when no value is better."""

    label: str
    values: tuple[str, ...]
    best: int | None = None


def comparison_head(
    item: MuralItem, photo_size: tuple[int, int], slots: SlotCollector, focus: Focus
) -> str:
    width = photo_size[0]
    overlay = marks(item, width)
    picture = photo_block(
        item.photo, photo_size, slots, focus=focus, overlay=overlay, class_name="photo rounded"
    )
    price = amount_div("price", item.price, width, PRICE_FONT)
    return div("versus-head", picture + text_div("title", item.title) + price, f"width:{width}px")


def comparison_row(line: ComparisonLine, width: int) -> str:
    style = f"width:{width}px"
    cells = "".join(
        div(
            "versus-value best" if index == line.best else "versus-value",
            text(value) or UNKNOWN_VALUE,
            style,
        )
        for index, value in enumerate(line.values)
    )
    return div("versus-line", text_div("fact-label", line.label) + div("versus-values", cells))


def assert_comparable(items: Sequence[MuralItem], lines: Sequence[ComparisonLine]) -> None:
    """A value short would put the others under the wrong product, which looks right and is not."""
    count = len(items)
    if not MIN_PRODUCTS <= count <= MAX_PRODUCTS:
        raise ValueError(f"compare {MIN_PRODUCTS} or {MAX_PRODUCTS} products, received {count}")
    for line in lines:
        if len(line.values) != count:
            raise ValueError(f"{line.label!r} has {len(line.values)} values for {count} products")
        if line.best is not None and line.best not in range(count):
            raise ValueError(f"{line.label!r} highlights value {line.best} of {count}")


def product_comparison(
    header: Header,
    items: Sequence[MuralItem],
    lines: Sequence[ComparisonLine],
    *,
    photo_ratio: float = 4 / 3,
    focus: Focus = CENTER,
    footer: str | None = None,
) -> Document:
    assert_comparable(items, lines)
    slots = SlotCollector()
    top = header_block(header, slots)
    width = column_width(len(items))
    size = (width, round(width / photo_ratio))
    heads = "".join(comparison_head(item, size, slots, focus) for item in items)
    table = "".join(comparison_row(line, width) for line in lines)
    return slots.document(
        mural_root(top, div("versus-heads", heads), div("versus", table), footer_block(footer))
    )
