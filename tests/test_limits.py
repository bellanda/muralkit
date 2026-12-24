"""Meta upload limits and reproducibility of the output."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

import muralkit.render
import pytest
from factories import HEADER, decode, document_of, make_item, noise_photo
from muralkit import (
    CHAT,
    Document,
    Header,
    MuralItem,
    MuralTooLargeError,
    render_mural,
    split_evenly,
)
from muralkit.canvas import MAX_FILE_BYTES, MAX_SIDE_PX
from muralkit.murals import GRID_MAX_ITEMS, ROWS_MAX_ITEMS, product_grid, product_rows
from muralkit.photos import encode_jpeg

CONCURRENT_THREADS = 4


def rows_document(count: int, photo: bytes | None = None) -> Document:
    return product_rows(HEADER, [make_item(photo=photo)] * count)


@pytest.mark.parametrize("count", [3, 7, 12])
def test_hd_stays_within_the_side_limit(count: int) -> None:
    plain = render_mural(rows_document(count), CHAT)

    hd = render_mural(rows_document(count), CHAT.hd())

    assert plain.height <= hd.height <= MAX_SIDE_PX
    assert hd.width <= MAX_SIDE_PX
    assert hd.width / plain.width == pytest.approx(hd.height / plain.height, rel=0.01)
    assert len(hd.data) <= MAX_FILE_BYTES


@pytest.mark.parametrize("canvas", [CHAT, CHAT.hd()], ids=["1x", "hd"])
def test_mural_too_long_is_refused_before_any_photo_is_read(
    canvas: muralkit.Canvas, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(muralkit.render, "prepare_slots", lambda *_: pytest.fail("photo read"))

    with pytest.raises(MuralTooLargeError, match="px per side"):
        render_mural(rows_document(400, noise_photo()), canvas)


@pytest.mark.parametrize(
    ("build", "count"), [(product_grid, GRID_MAX_ITEMS), (product_rows, ROWS_MAX_ITEMS)]
)
def test_advertised_item_limits_hold_for_the_longest_texts(
    build: Callable[..., Document], count: int
) -> None:
    long = "Mitsubishi Pajero Dakar HPE 4x4 " * 5
    item = MuralItem(long, "R$ 1.105.900,90", (long, long), None, 88, long)

    mural = render_mural(build(Header(long, long), [item] * count, footer=long[:60]))

    assert mural.height <= MAX_SIDE_PX


@pytest.mark.parametrize(
    ("count", "sizes"), [(0, []), (3, [3]), (8, [8]), (9, [4, 5]), (30, [8, 7, 7, 8])]
)
def test_split_evenly_leaves_no_lonely_item(count: int, sizes: list[int]) -> None:
    items = [make_item(number=number) for number in range(count)]

    parts = split_evenly(items, 8)

    assert [len(part) for part in parts] == sizes
    assert [item for part in parts for item in part] == items


def test_quality_falls_back_until_the_file_fits(monkeypatch: pytest.MonkeyPatch) -> None:
    document = rows_document(3, noise_photo())
    qualities: list[int] = []

    def recording_encode(image: object, quality: int) -> bytes:
        qualities.append(quality)
        return encode_jpeg(image, quality)

    monkeypatch.setattr(muralkit.render, "encode_jpeg", recording_encode)
    full = render_mural(document)
    monkeypatch.setattr(muralkit.render, "MAX_FILE_BYTES", len(full.data) - 1)

    smaller = render_mural(document)

    assert qualities == [86, 86, 76]
    assert len(smaller.data) < len(full.data)
    assert decode(smaller).shape == decode(full).shape


def test_file_that_never_fits_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(muralkit.render, "MAX_FILE_BYTES", 100)

    with pytest.raises(MuralTooLargeError, match="bytes, the limit is 100"):
        render_mural(rows_document(1))


def test_same_input_gives_same_bytes_serially_and_across_threads() -> None:
    names = ["product_grid", "product_rows", "product_tiles", "product_gallery"]
    documents = [document_of(name, noise_photo(seed)) for seed, name in enumerate(names)] * 3
    serial = [render_mural(document).data for document in documents]

    with ThreadPoolExecutor(CONCURRENT_THREADS) as pool:
        threaded = list(pool.map(lambda document: render_mural(document).data, documents))

    assert threaded == serial
    assert serial[:4] == serial[4:8]
    assert render_mural(documents[0], photo_workers=CONCURRENT_THREADS).data == serial[0]
