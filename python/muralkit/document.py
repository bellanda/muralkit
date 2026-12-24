"""A mural before rendering: markup plus the picture slots it refers to by name."""

from dataclasses import dataclass, field
from enum import Enum, auto

from muralkit.canvas import CHAT, Canvas
from muralkit.photos import CENTER, Focus


class SlotFit(Enum):
    """COVER crops the picture to fill the slot; LOGO shows all of it on its own background."""

    COVER = auto()
    LOGO = auto()


@dataclass(frozen=True)
class PhotoSlot:
    """`photo` is the encoded file; width and height are design pixels, before the canvas scale."""

    name: str
    photo: bytes = field(repr=False)
    width: int
    height: int
    focus: Focus = CENTER
    fit: SlotFit = SlotFit.COVER


@dataclass(frozen=True)
class Document:
    """`canvas` is the format the markup was laid out for; rendering it on another one would crop
    it, so `render_mural` refuses."""

    html: str
    slots: tuple[PhotoSlot, ...] = ()
    canvas: Canvas = CHAT
