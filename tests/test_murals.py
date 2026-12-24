"""Every mural renders, survives bad photos and keeps its layout."""

from collections.abc import Callable

import numpy as np
import pytest
from factories import HEADER, decode, document_of, make_item, solid_photo
from muralkit import (
    DARK,
    LIGHT,
    PORTRAIT,
    SQUARE,
    Document,
    Header,
    Mural,
    MuralItem,
    Theme,
    murals,
    render_mural,
)
from muralkit.murals import (
    CardGrid,
    ComparisonLine,
    FactList,
    FactTiles,
    Highlight,
    composed,
    product_comparison,
    product_gallery,
    product_grid,
    product_poster,
    product_rows,
    product_tiles,
)

MURAL_NAMES = [name for name in murals.__all__ if name[0].islower()]
CORRUPT_PHOTO = b"\xff\xd8 definitely not a jpeg"
# Inside the first card of a two column grid: the camera icon and its label.
PLACEHOLDER_DARKEST = 150
BADGE_DIFF_THRESHOLD = 40


@pytest.mark.parametrize("theme", [LIGHT, DARK], ids=["light", "dark"])
@pytest.mark.parametrize("name", MURAL_NAMES)
def test_mural_renders_as_jpeg(name: str, theme: Theme) -> None:
    document = document_of(name, solid_photo())
    canvas = document.canvas

    mural = render_mural(document, canvas, theme)

    assert mural.data.startswith(b"\xff\xd8") and mural.data.endswith(b"\xff\xd9")
    assert decode(mural).shape == (mural.height, mural.width, 3)
    assert mural.width == canvas.width
    assert mural.unreadable_slots == ()
    assert canvas.height in (None, mural.height)


def render_single(photo: bytes | None) -> Mural:
    return render_mural(product_rows(HEADER, [make_item(photo=photo)]))


@pytest.mark.parametrize("photo", [CORRUPT_PHOTO, b""], ids=["corrupt", "empty"])
def test_bad_photo_shows_the_placeholder(photo: bytes) -> None:
    missing = render_single(None)

    broken = render_single(photo)

    assert [slot.photo for slot in broken.unreadable_slots] == ([photo] if photo else [])
    np.testing.assert_array_equal(decode(broken), decode(missing))


def test_placeholder_is_visible_and_bad_photo_does_not_hide_good_ones() -> None:
    good, bad = make_item(photo=solid_photo()), make_item(photo=CORRUPT_PHOTO)

    mural = render_mural(product_grid(HEADER, [good, bad]))
    placeholder_area = decode(render_single(None))[200:330, 100:340]

    assert [slot.photo for slot in mural.unreadable_slots] == [bad.photo]
    assert placeholder_area.min() < PLACEHOLDER_DARKEST < placeholder_area.max()


@pytest.mark.parametrize("name", MURAL_NAMES)
def test_every_mural_survives_corrupt_photos(name: str) -> None:
    document = document_of(name, CORRUPT_PHOTO)
    canvas = document.canvas

    mural = render_mural(document, canvas)

    assert mural.unreadable_slots == document.slots


def test_gallery_takes_an_item_without_any_photo() -> None:
    mural = render_mural(product_gallery(make_item(), [b""]))

    assert mural.unreadable_slots == ()


@pytest.mark.parametrize(("count", "cards", "wide_rows"), [(2, 2, 0), (3, 2, 1), (5, 4, 1)])
def test_odd_item_of_two_columns_becomes_a_wide_row(count: int, cards: int, wide_rows: int) -> None:
    document = product_grid(HEADER, [make_item()] * count)

    mural = render_mural(document)
    # The gap between the two columns is page background unless a wide row crosses it.
    gap = decode(mural)[-100:-50, 532:548]

    assert document.html.count('class="card"') == cards
    assert document.html.count('class="row"') == wide_rows
    assert (gap.min() > 250) == bool(wide_rows)


def changed_pixels(document: Document, base: np.ndarray) -> np.ndarray:
    difference = np.abs(decode(render_mural(document)).astype(int) - base)
    return difference.max(axis=2) > BADGE_DIFF_THRESHOLD


CROWDED: dict[str, Callable[[MuralItem], Document]] = {
    "two columns": lambda item: product_grid(HEADER, [item] * 2),
    "three columns": lambda item: product_grid(HEADER, [item] * 3, columns=3),
    "comparison": lambda item: product_comparison(HEADER, [item] * 3, []),
    "tiles": lambda item: product_tiles(HEADER, [item] * 2),
    "poster": lambda item: product_poster(item, logo=solid_photo()),
}


@pytest.mark.parametrize("badge", ["Em preparação", "Aceita troca e financia em 60x"])
@pytest.mark.parametrize("name", CROWDED)
def test_badge_never_touches_the_number(name: str, badge: str) -> None:
    build = CROWDED[name]
    base = decode(render_mural(build(make_item(number=None, badge=None)))).astype(int)

    numbers = changed_pixels(build(make_item(number=88, badge=None)), base)
    badges = changed_pixels(build(make_item(number=None, badge=badge)), base)

    assert numbers.any() and badges.any()
    assert not (numbers & badges).any()


def test_badge_of_a_poster_shows_beside_the_logo() -> None:
    with_badge = render_mural(product_poster(make_item(badge="Em preparação"), logo=solid_photo()))
    without = render_mural(product_poster(make_item(badge=None), logo=solid_photo()))

    assert with_badge.data != without.data


def test_emoji_badge_and_broken_logo_leave_nothing_behind() -> None:
    clean = render_mural(product_grid(HEADER, [make_item(badge=None)] * 2))
    emoji = render_mural(product_grid(HEADER, [make_item(badge="🔥")] * 2))
    header = Header(HEADER.title, HEADER.subtitle, CORRUPT_PHOTO)
    broken_logo = render_mural(product_grid(header, [make_item(badge=None)] * 2))

    assert emoji.data == clean.data
    assert broken_logo.data == clean.data


@pytest.mark.parametrize(
    ("count", "line", "message"),
    [
        (1, None, "2 or 3 products, received 1"),
        (4, None, "2 or 3 products, received 4"),
        (3, ComparisonLine("Ano", ("2022", "2023")), "2 values for 3 products"),
        (2, ComparisonLine("Ano", ("2022", "2023"), best=2), "highlights value 2 of 2"),
    ],
)
def test_comparison_refuses_values_that_would_sit_under_the_wrong_product(
    count: int, line: ComparisonLine | None, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        product_comparison(HEADER, [make_item()] * count, [line] if line else [])


def test_document_is_only_drawn_on_the_format_it_was_laid_out_for() -> None:
    with pytest.raises(ValueError, match="laid out for 1080xany, asked to render on 1080x1080"):
        render_mural(product_grid(HEADER, [make_item()] * 7), SQUARE)
    with pytest.raises(ValueError, match="laid out for 1080x1350"):
        render_mural(product_poster(make_item(), PORTRAIT), SQUARE)


def test_composed_keeps_the_order_and_empty_sections_take_no_space() -> None:
    price = Highlight("R$ 1.200,00", "Total")
    empty = [FactList([]), FactTiles([]), CardGrid([]), Highlight("")]

    alone = render_mural(composed(HEADER, [price]))
    with_empty = render_mural(composed(HEADER, [*empty, price, *empty]))
    html = composed(HEADER, [FactList([], title="Peças", total="R$ 9,00"), price]).html

    assert with_empty.data == alone.data
    assert html.index("Peças") < html.index("R$ 9,00") < html.index("R$ 1.200,00")
