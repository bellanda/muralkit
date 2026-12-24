"""Image murals for WhatsApp, Instagram and Messenger: Rust renderer, Python API.

document = product_grid(Header("Até R$ 50 mil"), items)
mural = render_mural(document, CHAT, LIGHT.with_accent("#c8202f"))
mural.data  # JPEG bytes, within the Meta limits
"""

from muralkit.canvas import CHAT, LINK_PREVIEW, PORTRAIT, SQUARE, STORY, Canvas
from muralkit.document import Document, PhotoSlot
from muralkit.items import Fact, Header, Metric, MuralItem, split_evenly
from muralkit.photos import Focus, UnreadablePhotoError, photo_thumbnail
from muralkit.render import Mural, MuralTooLargeError, render_mural
from muralkit.theme import DARK, LIGHT, Theme

__all__ = [
    "CHAT",
    "DARK",
    "LIGHT",
    "LINK_PREVIEW",
    "PORTRAIT",
    "SQUARE",
    "STORY",
    "Canvas",
    "Document",
    "Fact",
    "Focus",
    "Header",
    "Metric",
    "Mural",
    "MuralItem",
    "MuralTooLargeError",
    "PhotoSlot",
    "Theme",
    "UnreadablePhotoError",
    "photo_thumbnail",
    "render_mural",
    "split_evenly",
]
