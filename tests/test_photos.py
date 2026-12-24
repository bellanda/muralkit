"""Decoding, cropping and logo fitting of the store's photos."""

import struct

import cv2
import muralkit.photos
import numpy as np
import pytest
from factories import encode
from muralkit import Focus, UnreadablePhotoError, photo_thumbnail
from muralkit.image_header import declared_size
from muralkit.photos import THUMBNAIL_WIDTH, crop_to_ratio, decode_photo, fit_logo

EXIF_ROTATE_90_CLOCKWISE = 6
# OpenCV reads it as float, which no code past the decoder expects.
HDR_FILE = encode(np.ones((8, 8, 3), np.float32), ".hdr")
RED, BLUE, WHITE, BLACK = (0, 0, 255), (255, 0, 0), (255, 255, 255), (0, 0, 0)


def with_exif_orientation(jpeg: bytes, orientation: int) -> bytes:
    """APP1 segment with a little-endian TIFF holding only the orientation tag."""
    entry = struct.pack("<HHIHH", 0x0112, 3, 1, orientation, 0)
    tiff = b"II*\x00" + struct.pack("<IH", 8, 1) + entry + struct.pack("<I", 0)
    payload = b"Exif\x00\x00" + tiff
    return jpeg[:2] + b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload + jpeg[2:]


@pytest.mark.parametrize("ratio", [16 / 9, 1.0, 9 / 16])
@pytest.mark.parametrize("corner", [(0, 0), (1, 0), (0, 1), (1, 1)])
def test_crop_respects_ratio_and_focus(ratio: float, corner: tuple[int, int]) -> None:
    rows, columns = np.indices((300, 400))
    image = np.dstack((rows, columns))

    crop = crop_to_ratio(image, ratio, Focus(*corner))
    height, width = crop.shape[:2]

    assert width / height == pytest.approx(ratio, rel=0.01)
    assert width == 400 or height == 300
    assert tuple(crop[0, 0]) == ((300 - height) * corner[1], (400 - width) * corner[0])


def test_exif_rotation_of_phone_photos_is_applied() -> None:
    image = np.zeros((16, 32, 3), dtype=np.uint8)
    image[:, :16], image[:, 16:] = RED, BLUE

    decoded = decode_photo(with_exif_orientation(encode(image, ".jpg"), EXIF_ROTATE_90_CLOCKWISE))

    assert decoded.shape == (32, 16, 3)
    assert decoded[4, 8, 2] > 200 and decoded[28, 8, 0] > 200


@pytest.mark.parametrize(
    ("image", "channels"),
    [
        (np.full((8, 8, 3), 65535, np.uint16), 3),
        (np.full((8, 8), 65535, np.uint16), 3),
        (np.full((8, 8), 255, np.uint8), 3),
        (np.full((8, 8, 4), 255, np.uint8), 4),
    ],
    ids=["16-bit", "16-bit-gray", "gray", "alpha"],
)
def test_png_variants_decode_to_8_bits(image: np.ndarray, channels: int) -> None:
    decoded = decode_photo(encode(image))

    assert decoded.dtype == np.uint8
    assert decoded.shape == (8, 8, channels)
    assert decoded.min() == 255


def test_logo_keeps_the_whole_drawing_on_its_own_background(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(muralkit.photos, "to_pixels", lambda image: image)
    logo = np.full((400, 400, 3), WHITE, np.uint8)
    logo[180:220, 40:360] = BLACK
    logo[180:220, 40:60], logo[180:220, 340:360] = RED, BLUE

    tile = fit_logo(encode(logo), 250, 104)

    drawn = np.argwhere((tile < 200).any(axis=2))
    (top, left), (bottom, right) = drawn.min(axis=0), drawn.max(axis=0)
    assert tile.shape == (104, 250, 3)
    assert tuple(tile[0, 0]) == WHITE and tuple(tile[-1, -1]) == WHITE
    assert (right - left + 1) / (bottom - top + 1) == pytest.approx(8, rel=0.1)
    assert tile[52, left + 2, 2] > 200 and tile[52, right - 2, 0] > 200


def test_logo_of_a_single_color_still_fits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(muralkit.photos, "to_pixels", lambda image: image)

    tile = fit_logo(encode(np.full((50, 50, 3), RED, np.uint8)), 250, 104)

    assert (tile == RED).all()


@pytest.mark.parametrize(("width", "expected"), [(400, 400), (3000, THUMBNAIL_WIDTH)])
def test_thumbnail_never_upscales(width: int, expected: int) -> None:
    photo = encode(np.full((width // 2, width, 4), 128, np.uint8))

    thumbnail = cv2.imdecode(np.frombuffer(photo_thumbnail(photo), np.uint8), cv2.IMREAD_COLOR)

    assert thumbnail.shape == (expected // 2, expected, 3)


def test_photo_above_the_pixel_budget_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(muralkit.photos, "MAX_PHOTO_PIXELS", 99)

    with pytest.raises(UnreadablePhotoError, match="too large: 10x10"):
        decode_photo(encode(np.zeros((10, 10, 3), np.uint8)))


def test_memory_bomb_is_refused_before_it_is_decoded(monkeypatch: pytest.MonkeyPatch) -> None:
    """A real 558 KB PNG of 14000x14000 took the process to 1.1 GB when the check came after."""
    tiny = encode(np.zeros((10, 10, 3), np.uint8))
    bomb = tiny[:16] + struct.pack(">II", 14_000, 14_000) + tiny[24:]
    monkeypatch.setattr(cv2, "imdecode", lambda *_: pytest.fail("decoded"))

    with pytest.raises(UnreadablePhotoError, match="too large: 14000x14000"):
        decode_photo(bomb)


@pytest.mark.parametrize("extension", [".jpg", ".png", ".webp", ".avif"])
def test_declared_size_matches_the_decoded_photo(extension: str) -> None:
    photo = encode(np.random.default_rng(0).integers(0, 255, (120, 200, 3), np.uint8), extension)

    assert declared_size(photo) == (200, 120)
    assert decode_photo(photo).shape == (120, 200, 3)


@pytest.mark.parametrize("depth", [10, 12])
def test_deep_avif_is_not_black(depth: int) -> None:
    """Phones with HDR save 10-bit AVIF; read as 16-bit it came out almost black."""
    white = np.full((64, 64, 3), (1 << depth) - 1, np.uint16)
    is_encoded, photo = cv2.imencode(".avif", white, [cv2.IMWRITE_AVIF_DEPTH, depth])
    assert is_encoded

    assert decode_photo(photo.tobytes()).min() > 250


def test_transparent_photo_gets_a_white_background() -> None:
    cutout = np.zeros((40, 40, 4), np.uint8)
    cutout[10:30, 10:30] = (*RED, 255)

    thumbnail = decode_photo(photo_thumbnail(encode(cutout)))

    assert thumbnail[2, 2].min() > 245
    assert thumbnail[20, 20, 2] > 240 and thumbnail[20, 20, 0] < 20


@pytest.mark.parametrize(("ink", "tile"), [(255, 20), (0, 255)], ids=["white logo", "black logo"])
def test_transparent_logo_gets_a_tile_it_reads_on(
    monkeypatch: pytest.MonkeyPatch, ink: int, tile: int
) -> None:
    monkeypatch.setattr(muralkit.photos, "to_pixels", lambda image: image)
    logo = np.zeros((100, 200, 4), np.uint8)
    logo[40:60, 50:150] = (ink, ink, ink, 255)

    fitted = fit_logo(encode(logo), 250, 104)

    assert (fitted[0, 0] == tile).all()
    assert (fitted[52, 125] == ink).all()


@pytest.mark.parametrize(
    "encoded",
    [b"", b"not an image", b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"RIFF1234WEBPVP8 ", HDR_FILE],
    ids=["empty", "garbage", "cut jpeg", "cut png", "cut webp", "hdr"],
)
def test_unreadable_bytes_are_refused(encoded: bytes) -> None:
    with pytest.raises(UnreadablePhotoError, match="unreadable photo"):
        photo_thumbnail(encoded)


def test_focus_outside_the_photo_is_refused() -> None:
    with pytest.raises(ValueError, match="from 0 to 1"):
        Focus(1.5, 0.5)
