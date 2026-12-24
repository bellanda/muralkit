"""Markup pieces shared by the murals. Every text goes through `text()`, which escapes it."""

import unicodedata
from dataclasses import dataclass, field
from enum import Enum
from functools import lru_cache
from html import escape
from math import ceil, floor
from typing import Final

from muralkit.canvas import CHAT, DESIGN_WIDTH, Canvas
from muralkit.document import Document, PhotoSlot, SlotFit
from muralkit.engine import KNOWN_CHARACTERS, has_glyph
from muralkit.items import Fact, Header, MuralItem
from muralkit.photos import CENTER, Focus

SIDE_PADDING: Final = 36
CONTENT_WIDTH: Final = DESIGN_WIDTH - 2 * SIDE_PADDING
GAP: Final = 24
PANEL_PADDING: Final = 32
FACT_COLUMNS: Final = 2
# Of one row of facts: the space between label and value, the value's font (`.fact-value`) and the
# room a label has beside a long value.
FACT_GAP: Final = 32
FACT_VALUE_PX: Final = 38
FACT_LABEL_WIDTH: Final = 460

LOGO_SIZE: Final = (250, 104)
CAMERA_ICON: Final = (
    '<svg width="72" height="72" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0'
    '-2-2h-3z"/>'
    '<circle cx="12" cy="13" r="3"/></svg>'
)
EMPTY_PHOTO_LABEL: Final = "Foto em breve"
# Smaller slots keep only the icon.
EMPTY_LABEL_MIN_SIZE: Final = (260, 190)

MIN_FONT_PX: Final = 34
# Upper estimates of a character's width in the bold weights, as a share of the font size.
DIGIT_EM: Final = 0.57
LETTER_EM: Final = 0.72
# "De R$ 129,90 por R$ 99,90" in the size of a plain price would take four lines.
SENTENCE_SHARE: Final = 0.72

# The number circle and its margins, which the badge on the other corner must not touch.
NUMBER_SPACE: Final = 132
BADGE_MARGIN: Final = 32
# On a photo narrower than this there is no room for a badge beside the number.
NARROW_PHOTO: Final = 400

# More than any mural shows. Without a cap a 200,000 character name costs seconds of layout.
MAX_TEXT_CHARS: Final = 300
# Control, format (joiners), surrogate, private and unassigned characters.
INVISIBLE_CATEGORIES: Final = frozenset({"Cc", "Cf", "Cs", "Co", "Cn"})
VARIATION_SELECTORS: Final = frozenset("\ufe0e\ufe0f")
# Dropping one of these would change the meaning of the text.
SPELLED_OUT: Final = {"≥": ">=", "≤": "<=", "→": "-", "➡": "-"}
NO_BREAK_SPACE: Final = "\u00a0"


class BadgePlace(Enum):
    """The value is the CSS class."""

    TOP = "badge"
    BOTTOM = "badge low"


@dataclass
class SlotCollector:
    """Names the photo slots while the markup is written, so both always agree."""

    slots: list[PhotoSlot] = field(default_factory=list)

    def photo(self, photo: bytes, size: tuple[int, int], focus: Focus = CENTER) -> str:
        return self.add(photo, size, focus, SlotFit.COVER)

    def logo(self, logo: bytes, size: tuple[int, int]) -> str:
        return self.add(logo, size, CENTER, SlotFit.LOGO)

    def add(self, photo: bytes, size: tuple[int, int], focus: Focus, fit: SlotFit) -> str:
        name = f"slot-{len(self.slots)}"
        self.slots.append(PhotoSlot(name, photo, *size, focus, fit))
        return f'<img src="{name}" style="{box(*size)}">'

    def document(self, html: str, canvas: Canvas = CHAT) -> Document:
        return Document(html, tuple(self.slots), canvas)


@lru_cache(maxsize=KNOWN_CHARACTERS)
def drawable(character: str) -> str:
    """The character, or its plain form ("𝐎" is typed by sellers as a bold O), or nothing: what no
    font draws, emoji included, would show up as an empty box."""
    is_invisible = unicodedata.category(character) in INVISIBLE_CATEGORIES
    if is_invisible or character in VARIATION_SELECTORS:
        return ""
    plain = SPELLED_OUT.get(character) or unicodedata.normalize("NFKC", character)
    if has_glyph(character):
        return character
    return plain if all(map(has_glyph, plain)) else ""


def text(value: str) -> str:
    """What a person typed, as markup: escaped, on one line, only characters we can draw."""
    shortened = value[:MAX_TEXT_CHARS] + ("…" if len(value) > MAX_TEXT_CHARS else "")
    # NFC first: macOS sends "ç" as two characters and the loose cedilla would be judged alone.
    one_line = " ".join(unicodedata.normalize("NFC", shortened).split())
    return escape(" ".join("".join(map(drawable, one_line)).split()), quote=True)


def box(width: int, height: int) -> str:
    return f"width:{width}px;height:{height}px"


def div(class_name: str, content: str, style: str = "") -> str:
    style_attribute = f' style="{style}"' if style else ""
    return f'<div class="{class_name}"{style_attribute}>{content}</div>'


def text_div(class_name: str, value: str | None) -> str:
    """Nothing at all for a missing value: an empty block would still take its gap, and a badge
    made only of emoji would be an empty pill."""
    markup = text(value or "")
    return div(class_name, markup) if markup else ""


def width_in_ems(word: str) -> float:
    """Upper estimate, as a share of the font size."""
    return sum(LETTER_EM if character.isalpha() else DIGIT_EM for character in word)


def fitted_font(markup: str, room: int, largest: int) -> int:
    """Font size at which the longest word fits in `room` pixels."""
    longest = max(map(width_in_ems, markup.split(" ")))
    return max(MIN_FONT_PX, min(largest, floor(room / longest)))


def amount_markup(value: str | None) -> str:
    return text(value or "").replace("R$ ", f"R${NO_BREAK_SPACE}")


def amount_font(value: str | None, room: int, font_px: int) -> int:
    """`font_px`, or less for a long number and for a sentence ("de ... por ...")."""
    markup = amount_markup(value)
    if not markup:
        return font_px
    return fitted_font(markup, room, round(font_px * SENTENCE_SHARE) if " " in markup else font_px)


def sized_amount(class_name: str, value: str | None, room: int, size: int) -> str:
    markup = amount_markup(value)
    return div(class_name, markup, f"font-size:{size}px;max-width:{room}px") if markup else ""


def amount_div(class_name: str, value: str | None, room: int, font_px: int) -> str:
    """A price or another number that must never be cut: "R$ 129,90" shown as "R$ 129,9" is another
    price. A long one gets a smaller font, a sentence wraps between words."""
    return sized_amount(class_name, value, room, amount_font(value, room, font_px))


def column_width(columns: int, available: int = CONTENT_WIDTH) -> int:
    return (available - GAP * (columns - 1)) // columns


def header_block(header: Header, slots: SlotCollector) -> str:
    titles = text_div("heading", header.title) + text_div("subheading", header.subtitle)
    logo = div("photo logo", slots.logo(header.logo, LOGO_SIZE)) if header.logo else ""
    return div("header", div("header-text", titles) + logo)


def footer_block(message: str | None) -> str:
    return text_div("footer", message)


def empty_photo(size: tuple[int, int]) -> str:
    has_room = size[0] >= EMPTY_LABEL_MIN_SIZE[0] and size[1] >= EMPTY_LABEL_MIN_SIZE[1]
    label = f"<div>{EMPTY_PHOTO_LABEL}</div>" if has_room else ""
    return div("empty-photo", CAMERA_ICON + label)


def photo_block(
    photo: bytes | None,
    size: tuple[int, int],
    slots: SlotCollector,
    *,
    focus: Focus = CENTER,
    overlay: str = "",
    class_name: str = "photo",
) -> str:
    """The placeholder always sits under the photo and shows when the file is missing or broken."""
    picture = slots.photo(photo, size, focus) if photo else ""
    return div(class_name, empty_photo(size) + picture + overlay, box(*size))


def number_mark(number: int | None) -> str:
    return "" if number is None else div("number", str(number))


def badge_mark(badge: str | None, photo_width: int, place: BadgePlace) -> str:
    beside_number = NUMBER_SPACE if place is BadgePlace.TOP else BADGE_MARGIN
    markup = text(badge or "")
    return div(place.value, markup, f"max-width:{photo_width - beside_number}px") if markup else ""


def marks(item: MuralItem, photo_width: int, place: BadgePlace | None = None) -> str:
    """The number is drawn last so that nothing covers what the customer answers with."""
    by_width = BadgePlace.BOTTOM if photo_width < NARROW_PHOTO else BadgePlace.TOP
    return badge_mark(item.badge, photo_width, place or by_width) + number_mark(item.number)


def text_lines(lines: tuple[str, ...]) -> str:
    return "".join(text_div("line", line) for line in lines)


def fact_label_width(value: str) -> int:
    """A short value ("R$ 90,00") leaves its space to the label: an item of an order or of a quote
    is a long label beside a price."""
    row = CONTENT_WIDTH - 2 * PANEL_PADDING - FACT_GAP
    return max(FACT_LABEL_WIDTH, row - ceil(width_in_ems(text(value)) * FACT_VALUE_PX))


def fact_row(fact: Fact) -> str:
    label = text(fact.label)
    style = f"max-width:{fact_label_width(fact.value)}px"
    return div(
        "fact",
        (div("fact-label", label, style) if label else "") + text_div("fact-value", fact.value),
    )


def fact_rows(facts: tuple[Fact, ...]) -> str:
    rows = "".join(map(fact_row, facts))
    return div("panel facts", rows) if rows else ""


def fact_tiles(facts: tuple[Fact, ...]) -> str:
    """Label over value in two columns: half the height of `fact_rows` for short values."""
    style = f"width:{column_width(FACT_COLUMNS, CONTENT_WIDTH - 2 * PANEL_PADDING)}px"
    pairs = (
        text_div("fact-label", fact.label) + text_div("fact-value", fact.value) for fact in facts
    )
    tiles = "".join(div("fact-tile", pair, style) for pair in pairs)
    return div("panel fact-tiles", tiles) if tiles else ""


def mural_root(*sections: str) -> str:
    return div("mural", "".join(sections))
