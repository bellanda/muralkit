"""Size an image file declares in its header, read without decoding a pixel.

A 558 KB PNG can declare 14000x14000 and take 1 GB to decode, enough to kill a worker with an
860 MB limit. Only the formats listed here are accepted at all: OpenCV would also open TIFF, HDR
or PPM, which no phone or store sends.
"""

import struct
from collections.abc import Callable
from typing import Final

PNG_SIGNATURE: Final = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE: Final = b"\xff\xd8"
WEBP_SIGNATURE: Final = (b"RIFF", b"WEBP")
AVIF_BRANDS: Final = (b"avif", b"avis")
# `ftyp` lists every brand the file is compatible with in its first bytes.
BRAND_AREA: Final = slice(8, 64)

JPEG_MARKER: Final = 0xFF
# Start-of-frame markers, the ones followed by the size. C4, C8 and CC share the range but are not.
JPEG_FRAME_MARKERS: Final = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
JPEG_MARKERS_WITHOUT_LENGTH: Final = frozenset({0x01, *range(0xD0, 0xD9)})
VP8_SIZE_MASK: Final = 0x3FFF


def is_jpeg(encoded: bytes) -> bool:
    return encoded.startswith(JPEG_SIGNATURE)


def is_avif(encoded: bytes) -> bool:
    return encoded[4:8] == b"ftyp" and any(brand in encoded[BRAND_AREA] for brand in AVIF_BRANDS)


def is_webp(encoded: bytes) -> bool:
    return (encoded[:4], encoded[8:12]) == WEBP_SIGNATURE


def png_size(encoded: bytes) -> tuple[int, int]:
    return struct.unpack(">II", encoded[16:24])


def jpeg_size(encoded: bytes) -> tuple[int, int]:
    position = len(JPEG_SIGNATURE)
    while encoded[position] == JPEG_MARKER:
        marker = encoded[position + 1]
        if marker in JPEG_FRAME_MARKERS:
            height, width = struct.unpack(">HH", encoded[position + 5 : position + 9])
            return width, height
        if marker == JPEG_MARKER:
            position += 1
        elif marker in JPEG_MARKERS_WITHOUT_LENGTH:
            position += 2
        else:
            position += 2 + int.from_bytes(encoded[position + 2 : position + 4])
    raise ValueError(f"JPEG without a frame header: byte {position} is not a marker")


def webp_size(encoded: bytes) -> tuple[int, int]:
    chunk = encoded[12:16]
    if chunk == b"VP8X":
        width, height = encoded[24:27], encoded[27:30]
        return int.from_bytes(width, "little") + 1, int.from_bytes(height, "little") + 1
    if chunk == b"VP8L":
        bits = int.from_bytes(encoded[21:25], "little")
        return (bits & VP8_SIZE_MASK) + 1, (bits >> 14 & VP8_SIZE_MASK) + 1
    width, height = struct.unpack("<HH", encoded[26:30])
    return width & VP8_SIZE_MASK, height & VP8_SIZE_MASK


def avif_size(encoded: bytes) -> tuple[int, int]:
    """Largest `ispe` (picture size) inside the `meta` box; a file also lists tiles and alpha.

    Bounded to that box because four random bytes of the compressed picture may spell "ispe".
    """
    start = 0
    while encoded[start + 4 : start + 8] != b"meta":
        box_length = int.from_bytes(encoded[start : start + 4])
        if box_length <= 0 or start >= len(encoded):
            raise ValueError("AVIF without a meta box")
        start += box_length
    meta = encoded[start : start + int.from_bytes(encoded[start : start + 4])]
    sizes = [struct.unpack(">II", piece[4:12]) for piece in meta.split(b"ispe")[1:]]
    return max(sizes, key=lambda size: size[0] * size[1])


def size_reader(encoded: bytes) -> Callable[[bytes], tuple[int, int]]:
    if is_jpeg(encoded):
        return jpeg_size
    if encoded.startswith(PNG_SIGNATURE):
        return png_size
    if is_webp(encoded):
        return webp_size
    if is_avif(encoded):
        return avif_size
    raise ValueError(f"not a JPEG, PNG, WebP or AVIF: starts with {encoded[:12]!r}")


def declared_size(encoded: bytes) -> tuple[int, int]:
    """Width and height; `ValueError` for another format or a damaged header."""
    try:
        return size_reader(encoded)(encoded)
    except (struct.error, IndexError) as error:
        raise ValueError(f"damaged image header in a file of {len(encoded)} bytes") from error
