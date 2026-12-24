"""Very long names must be clamped inside their card, without pushing other content away."""

import re
from collections.abc import Callable

import numpy as np
import pytest
from factories import HEADER, decode, make_item, solid_photo
from muralkit import (
    CHAT,
    LIGHT,
    LINK_PREVIEW,
    SQUARE,
    Canvas,
    Document,
    Fact,
    Header,
    Metric,
    MuralItem,
    render_mural,
)
from muralkit.murals import (
    link_preview,
    notice,
    period_summary,
    product_comparison,
    product_gallery,
    product_grid,
    product_poster,
    product_rows,
    product_spotlight,
    product_tiles,
)
from muralkit.murals.link_preview import PHOTO_SIZE
from muralkit.murals.poster import TEXT_HEIGHT
from muralkit.render import glue_pairs

LONG_WORDS = "Chevrolet Onix Plus Premier "
UNBROKEN_WORD = "W" * 300
PAGE_MARGIN = 30
# Pixels of the digit that changes, well above JPEG noise; 34 px text has digits of ~24 px.
INK_DIFFERENCE = 90
MIN_DIGIT_HEIGHT = 18
BACKGROUND_TOLERANCE = 8
# One more title line and two more lines of text, per row of cards.
MAX_GROWTH_PER_ROW = 160
POSTER_PHOTO_HEIGHT = 1080 - TEXT_HEIGHT

Builder = Callable[[MuralItem], Document]

FLOWING: dict[str, tuple[Builder, int]] = {
    "grid": (lambda item: product_grid(HEADER, [item] * 4), 2),
    "rows": (lambda item: product_rows(HEADER, [item] * 3), 3),
    "comparison": (lambda item: product_comparison(HEADER, [item] * 3, []), 1),
}


def long_item(text: str, price: str = "R$ 50.000", badge: str = "Novo") -> MuralItem:
    return MuralItem(text, price, (text, text), number=1, badge=badge)


def assert_margins_untouched(image: np.ndarray) -> None:
    background = np.array([int(LIGHT.background[i : i + 2], 16) for i in (5, 3, 1)])
    for margin in (image[:, :PAGE_MARGIN], image[:, -PAGE_MARGIN:], image[-PAGE_MARGIN:]):
        assert np.abs(margin.astype(int) - background).max() <= BACKGROUND_TOLERANCE


@pytest.mark.parametrize("name", FLOWING)
def test_long_text_stays_in_the_card_and_height_is_clamped(name: str) -> None:
    build, rows = FLOWING[name]

    short = render_mural(build(make_item()), CHAT)
    long = render_mural(build(long_item(LONG_WORDS * 8)), CHAT)
    longer = render_mural(build(long_item(LONG_WORDS * 80)), CHAT)
    unbroken = render_mural(build(long_item(UNBROKEN_WORD)), CHAT)

    assert long.height == longer.height
    assert longer.height - short.height <= rows * MAX_GROWTH_PER_ROW
    assert unbroken.height <= longer.height
    assert_margins_untouched(decode(longer))
    assert_margins_untouched(decode(unbroken))


def test_poster_with_long_text_is_not_cut_at_the_bottom() -> None:
    mural = render_mural(product_poster(long_item(LONG_WORDS * 8)), SQUARE)

    assert_margins_untouched(decode(mural)[POSTER_PHOTO_HEIGHT + 1 :])


def test_link_preview_keeps_the_last_line_with_a_title_of_two_lines() -> None:
    def strip(subtitle: str) -> np.ndarray:
        header = Header(LONG_WORDS * 5, subtitle, solid_photo())
        mural = render_mural(link_preview(header, solid_photo()), LINK_PREVIEW)
        return decode(mural)[PHOTO_SIZE[1] :]

    first, second = strip("14 de março · Centro"), strip("15 de abril · Centro")

    assert not np.array_equal(first, second), "the date is not on the picture"
    assert first[-24:].min() > 240, "text touches the bottom edge"


PUSHED_OUT: dict[str, tuple[Builder, Canvas, str, str]] = {
    "poster-price": (product_poster, SQUARE, "price", "R$ 99.999"),
    "spotlight-price": (lambda item: product_spotlight(HEADER, item), CHAT, "price", "R$ 99.999"),
    "rows-badge": (lambda item: product_rows(HEADER, [item]), CHAT, "badge", "Usado"),
}


@pytest.mark.parametrize("name", PUSHED_OUT)
def test_unbroken_word_keeps_price_and_badge_visible(name: str) -> None:
    build, canvas, field, other_value = PUSHED_OUT[name]

    first = render_mural(build(long_item(UNBROKEN_WORD)), canvas)
    second = render_mural(build(long_item(UNBROKEN_WORD, **{field: other_value})), canvas)

    # Identical files mean the changed value is not on the picture at all.
    assert first.data != second.data


def test_long_header_and_footer_wrap_inside_the_margins() -> None:
    header = Header(LONG_WORDS * 5, LONG_WORDS * 5)

    mural = render_mural(product_rows(header, [make_item()], footer=LONG_WORDS * 5))

    assert_margins_untouched(decode(mural))


def test_long_header_stops_at_two_lines_and_keeps_the_logo() -> None:
    logo = solid_photo()

    long = render_mural(product_rows(Header(UNBROKEN_WORD, None, logo), [make_item()]))
    longer = render_mural(product_rows(Header(UNBROKEN_WORD * 4, None, logo), [make_item()]))
    without_logo = render_mural(product_rows(Header(UNBROKEN_WORD), [make_item()]))

    assert long.height == longer.height
    logo_corner = (slice(40, 220), slice(800, 1030))
    assert not np.array_equal(decode(long)[logo_corner], decode(without_logo)[logo_corner])


def test_badge_of_the_odd_wide_row_is_not_cut() -> None:
    """Beside a wide photo the chip has no room, so the badge moves onto the photo."""
    items = [long_item(LONG_WORDS, price="R$ 1.105.900", badge="Em preparação")] * 3

    mural = render_mural(product_grid(HEADER, items), CHAT)

    card_right_edge = decode(mural)[-250:-150, 1020:1040]
    assert card_right_edge.min() > 240


PRICED: dict[str, tuple[Callable[[str], Document], Canvas]] = {
    "grid": (lambda price: product_grid(HEADER, [make_item(price=price)] * 2), CHAT),
    "three columns": (
        lambda price: product_grid(HEADER, [make_item(price=price)] * 3, columns=3),
        CHAT,
    ),
    "rows": (lambda price: product_rows(HEADER, [make_item(price=price)]), CHAT),
    "tiles": (lambda price: product_tiles(HEADER, [make_item(price=price)]), CHAT),
    "comparison": (
        lambda price: product_comparison(HEADER, [make_item(price=price)] * 3, []),
        CHAT,
    ),
    "gallery": (lambda price: product_gallery(make_item(price=price), []), CHAT),
    "spotlight": (lambda price: product_spotlight(HEADER, make_item(price=price)), CHAT),
    "poster": (lambda price: product_poster(make_item(price=price), footer="Fale"), SQUARE),
    "summary": (lambda price: period_summary(HEADER, [Metric("Vendas", price)]), CHAT),
    "facts": (lambda price: notice(HEADER, [Fact(LONG_WORDS * 3, price)]), CHAT),
}


@pytest.mark.parametrize(
    "price", ["De R$ 1.129,90 por R$ 99,9{}", "a partir de R$ 45.90{}", "R$ 1.234.567,8{}"]
)
@pytest.mark.parametrize("name", PRICED)
def test_last_digit_of_any_price_is_on_the_picture(name: str, price: str) -> None:
    """A price cut at the end is another price: 1 and 8 there must give different pictures, and
    the ink must stay out of the page margins."""
    build, canvas = PRICED[name]

    one, eight = (decode(render_mural(build(price.format(digit)), canvas)) for digit in "18")
    ink = np.argwhere(np.abs(one.astype(int) - eight).max(axis=2) > INK_DIFFERENCE)

    assert np.ptp(ink[:, 0]) >= MIN_DIGIT_HEIGHT, "the digit is cut or missing"
    assert ink[:, 1].max() < CHAT.width - PAGE_MARGIN


def test_numbers_of_one_summary_share_the_font_of_the_longest() -> None:
    values = ("R$ 1.234.567,89", "33 mil", "R$ 37,40", "4,37")

    html = period_summary(HEADER, [Metric("Vendas", value) for value in values]).html

    sizes = re.findall(r'class="metric-value" style="font-size:(\d+)px', html)
    alone = period_summary(HEADER, [Metric("Vendas", values[0])]).html
    assert len(sizes) == len(values) and len(set(sizes)) == 1
    assert f"font-size:{sizes[0]}px" in alone


def test_long_label_uses_the_room_a_short_value_leaves() -> None:
    label = "Troca de pastilhas e discos dianteiros"

    beside_price = render_mural(notice(HEADER, [Fact(label, "R$ 90,00")]))
    one_line = render_mural(notice(HEADER, [Fact("Troca", "R$ 90,00")]))
    beside_text = render_mural(notice(HEADER, [Fact(label, "Rua Sete de Setembro, 120, Centro")]))

    assert beside_price.height == one_line.height < beside_text.height


def test_line_never_starts_with_a_separator_nor_ends_in_the_currency() -> None:
    document = notice(HEADER, [Fact("Faixa", "R$ 10 a R$ 20 · mês — ano")])

    assert glue_pairs("R$ 10 · mês — ano") == "R$\u00a010\u00a0· mês\u00a0— ano"
    assert "R$ 10 a R$ 20 · mês — ano" in document.html, "the document keeps the app's text"
