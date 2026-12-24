"""Encoded photo (AVIF, JPEG, PNG, WebP) to the exact pixels a slot of the mural needs.

OpenCV does it because it reads AVIF, which the renderer does not. It releases the GIL, so slots
can be prepared on threads. The app decides how many threads OpenCV itself uses; a server that
already renders on several threads usually wants `cv2.setNumThreads(1)`.
"""

from dataclasses import dataclass
from typing import Final

import cv2
import numpy as np

from muralkit._native import Pixels
from muralkit.image_header import declared_size, is_avif, is_jpeg

MAX_PHOTO_PIXELS: Final = 50_000_000
OPAQUE: Final = 255
CHANNELS_WITH_ALPHA: Final = 4
WHITE: Final = (255, 255, 255)
INK: Final = (20, 20, 20)

THUMBNAIL_WIDTH: Final = 1000
THUMBNAIL_QUALITY: Final = 90

# How far a pixel may be from the corner color and still count as the margin of a logo.
LOGO_MARGIN_TOLERANCE: Final = 24
# Share of the tile the drawing of the logo may take.
LOGO_FILL: Final = 0.86
# A transparent logo brighter than this (0 to 255) was made for a dark background.
LIGHT_LOGO: Final = 160


class UnreadablePhotoError(ValueError):
    """Not a JPEG, PNG, WebP or AVIF that OpenCV decodes, or too large to decode safely."""


@dataclass(frozen=True)
class Focus:
    """Point of the photo that survives the crop: 0,0 is the top left, 1,1 the bottom right."""

    x: float = 0.5
    y: float = 0.5

    def __post_init__(self) -> None:
        if not (0 <= self.x <= 1 and 0 <= self.y <= 1):
            raise ValueError(f"focus goes from 0 to 1 on each axis, received {self.x}, {self.y}")


CENTER: Final = Focus()


def assert_safe_size(encoded: bytes) -> None:
    """Checked on the header: decoding first is what a memory bomb wants."""
    try:
        width, height = declared_size(encoded)
    except ValueError as error:
        raise UnreadablePhotoError(f"unreadable photo: {error}") from error
    if height * width > MAX_PHOTO_PIXELS:
        raise UnreadablePhotoError(f"photo too large: {width}x{height}, max {MAX_PHOTO_PIXELS} px")


def decode_with(encoded: bytes, flag: int) -> np.ndarray:
    image = cv2.imdecode(np.frombuffer(encoded, dtype=np.uint8), flag)
    if image is None:
        raise UnreadablePhotoError(f"unreadable photo: {len(encoded)} bytes, damaged file")
    return image


def decode_photo(encoded: bytes) -> np.ndarray:
    """BGR or BGRA, 8 bits. JPEG goes through `IMREAD_COLOR` because only that flag applies the EXIF
    rotation of phone photos; the other formats keep their alpha."""
    assert_safe_size(encoded)
    image = decode_with(encoded, cv2.IMREAD_COLOR if is_jpeg(encoded) else cv2.IMREAD_UNCHANGED)
    if image.dtype == np.uint16 and is_avif(encoded):
        # A 10 or 12-bit photo comes as 0-1023 or 0-4095 inside 16 bits, so scaling it like a
        # 16-bit PNG gives a black picture. This flag makes the decoder itself deliver 8 bits.
        image = decode_with(encoded, cv2.IMREAD_COLOR)
    elif image.dtype == np.uint16:
        image = cv2.convertScaleAbs(image, alpha=OPAQUE / np.iinfo(np.uint16).max)
    return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR) if image.ndim == 2 else image


def flatten_alpha(image: np.ndarray, background: tuple[int, int, int] = WHITE) -> np.ndarray:
    """BGR over a solid color: JPEG has no transparency and would show it as black."""
    if image.shape[2] != CHANNELS_WITH_ALPHA:
        return image
    alpha = image[:, :, 3:].astype(np.float32) / OPAQUE
    blended = image[:, :, :3] * alpha + np.array(background, np.float32) * (1 - alpha)
    return np.rint(blended).astype(np.uint8)


def photo_thumbnail(encoded: bytes) -> bytes:
    """Small JPEG to keep next to the original: a mural reads it ~12x faster than a full AVIF.

    Wide enough for a two-column card at HD scale; a hero photo in HD still wants the original.
    """
    image = flatten_alpha(decode_photo(encoded))
    height, width = image.shape[:2]
    if width > THUMBNAIL_WIDTH:
        size = (THUMBNAIL_WIDTH, max(1, round(height * THUMBNAIL_WIDTH / width)))
        image = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
    return encode_jpeg(image, THUMBNAIL_QUALITY)


def encode_jpeg(image: np.ndarray, quality: int) -> bytes:
    """4:4:4 keeps small colored text sharp, which 4:2:0 smears."""
    options = [
        cv2.IMWRITE_JPEG_QUALITY,
        quality,
        cv2.IMWRITE_JPEG_SAMPLING_FACTOR,
        cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444,
    ]
    is_encoded, jpeg = cv2.imencode(".jpg", image, options)
    if not is_encoded:
        raise ValueError(f"JPEG encoding failed for an image of shape {image.shape}")
    return jpeg.tobytes()


def crop_to_ratio(image: np.ndarray, ratio: float, focus: Focus = CENTER) -> np.ndarray:
    """Largest window of `ratio` (width / height) that fits, placed over `focus`."""
    height, width = image.shape[:2]
    crop_width = max(1, min(width, round(height * ratio)))
    crop_height = max(1, min(height, round(width / ratio)))
    left = round((width - crop_width) * focus.x)
    top = round((height - crop_height) * focus.y)
    return image[top : top + crop_height, left : left + crop_width]


def resize_to(image: np.ndarray, width: int, height: int) -> np.ndarray:
    is_shrinking = image.shape[1] > width
    interpolation = cv2.INTER_AREA if is_shrinking else cv2.INTER_CUBIC
    return cv2.resize(image, (width, height), interpolation=interpolation)


def fit_photo(encoded: bytes, width: int, height: int, focus: Focus = CENTER) -> Pixels:
    """Crop and resize to exactly `width` x `height`."""
    cropped = crop_to_ratio(decode_photo(encoded), width / height, focus)
    return to_pixels(resize_to(flatten_alpha(cropped), width, height))


def trim_margin(image: np.ndarray) -> np.ndarray:
    """Cut the border that has the color of the top left corner."""
    distance = np.abs(image.astype(np.int16) - image[0, 0].astype(np.int16)).max(axis=2)
    is_drawing = distance > LOGO_MARGIN_TOLERANCE
    rows, columns = np.flatnonzero(is_drawing.any(axis=1)), np.flatnonzero(is_drawing.any(axis=0))
    if rows.size == 0:
        return image
    return image[rows[0] : rows[-1] + 1, columns[0] : columns[-1] + 1]


def logo_on_tile(logo: np.ndarray) -> np.ndarray:
    """A transparent logo gets the tile it reads on: white letters would vanish on a white one."""
    if logo.shape[2] != CHANNELS_WITH_ALPHA:
        return logo
    visible = logo[:, :, 3] > OPAQUE // 2
    is_light = visible.any() and logo[visible][:, :3].mean() > LIGHT_LOGO
    return flatten_alpha(logo, INK if is_light else WHITE)


def fit_logo(encoded: bytes, width: int, height: int) -> Pixels:
    """Whole logo centered on a tile of its own background: store logos come as squares with wide
    margins, and cropping them like a photo cuts letters."""
    logo = logo_on_tile(decode_photo(encoded))
    drawing = trim_margin(logo)
    scale = min(width / drawing.shape[1], height / drawing.shape[0]) * LOGO_FILL
    size = (max(1, round(drawing.shape[1] * scale)), max(1, round(drawing.shape[0] * scale)))
    tile = np.empty((height, width, logo.shape[2]), dtype=np.uint8)
    tile[:] = logo[0, 0]
    left, top = (width - size[0]) // 2, (height - size[1]) // 2
    tile[top : top + size[1], left : left + size[0]] = resize_to(drawing, *size)
    return to_pixels(tile)


def to_pixels(image: np.ndarray) -> Pixels:
    rgba = np.ascontiguousarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGBA))
    height, width = rgba.shape[:2]
    return Pixels(rgba.reshape(-1), width, height)
