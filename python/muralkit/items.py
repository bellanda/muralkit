"""What a mural shows, free of any app's vocabulary: an adapter per app maps its rows to these."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from math import ceil


@dataclass(frozen=True)
class MuralItem:
    """One product. `number` is what the customer answers with ("quero o 3"): fill it in every list
    and keep the number -> product map of the message that was sent."""

    title: str
    price: str | None = None
    lines: tuple[str, ...] = ()
    photo: bytes | None = field(default=None, repr=False)
    number: int | None = None
    badge: str | None = None


@dataclass(frozen=True)
class Header:
    title: str
    subtitle: str | None = None
    logo: bytes | None = field(default=None, repr=False)


@dataclass(frozen=True)
class Fact:
    """A label and its value: "Câmbio" / "Automático"."""

    label: str
    value: str


@dataclass(frozen=True)
class Metric:
    """A big number of a summary, with an optional note such as "3 a mais que ontem"."""

    label: str
    value: str
    note: str | None = None


def split_evenly(items: Sequence[MuralItem], max_per_mural: int) -> list[Sequence[MuralItem]]:
    """Parts of similar size: 9 items at 8 per mural make 5 + 4, not 8 and a lonely one."""
    parts = ceil(len(items) / max_per_mural)
    edges = [round(len(items) * part / parts) for part in range(parts + 1)] if parts else [0]
    return [items[start:end] for start, end in pairwise(edges)]
