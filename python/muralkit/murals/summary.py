"""Numbers of a period: big metrics on top, an optional ranking below."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from muralkit.blocks import (
    SlotCollector,
    amount_font,
    column_width,
    div,
    footer_block,
    header_block,
    mural_root,
    sized_amount,
    text_div,
)
from muralkit.document import Document
from muralkit.items import Header, Metric

METRIC_COLUMNS: Final = 2
METRIC_FONT: Final = 88
METRIC_PADDING: Final = 60
FULL_BAR_PERCENT: Final = 100


@dataclass(frozen=True)
class RankedLine:
    """`share` from 0 to 1 is the length of the bar."""

    label: str
    value: str
    share: float


def metric_tile(metric: Metric, width: int, font_px: int) -> str:
    body = (
        text_div("fact-label", metric.label)
        + sized_amount("metric-value", metric.value, width - METRIC_PADDING, font_px)
        + text_div("line", metric.note)
    )
    return div("metric", body, f"width:{width}px")


def metric_tiles(metrics: Sequence[Metric]) -> str:
    """One font for all, the one the longest value needs: side by side, a larger number reads as
    a more important one."""
    width = column_width(METRIC_COLUMNS)
    room = width - METRIC_PADDING
    fonts = (amount_font(metric.value, room, METRIC_FONT) for metric in metrics)
    font_px = min(fonts, default=METRIC_FONT)
    return div("cards", "".join(metric_tile(metric, width, font_px) for metric in metrics))


def ranked_row(line: RankedLine) -> str:
    percent = round(max(0.0, min(1.0, line.share)) * FULL_BAR_PERCENT)
    labels = div("rank-labels", text_div("rank-label", line.label) + text_div("", line.value))
    return div("rank", labels + div("bar", div("bar-fill", "", f"width:{percent}%")))


def period_summary(
    header: Header,
    metrics: Sequence[Metric],
    ranking: Sequence[RankedLine] = (),
    *,
    ranking_title: str | None = None,
    footer: str | None = None,
) -> Document:
    slots = SlotCollector()
    top = header_block(header, slots)
    rows = text_div("panel-title", ranking_title) + "".join(ranked_row(line) for line in ranking)
    panel = div("panel ranking", rows) if ranking else ""
    return slots.document(mural_root(top, metric_tiles(metrics), panel, footer_block(footer)))
