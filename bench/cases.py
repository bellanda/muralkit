"""Default case provider: the fictional store of `examples/quickstart.py`, so anyone can run it."""

import sys
from dataclasses import replace
from functools import cache
from pathlib import Path
from typing import Final

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "examples"))

from case import CASES, Case
from muralkit import CHAT, Canvas, Document, Header, MuralItem, Theme, photo_thumbnail
from muralkit.murals import product_gallery, product_grid, product_rows
from muralkit.photos import decode_photo
from quickstart import CARS, FACTS, FOCUS, STORE_THEME, car_item, car_photo, store_logo

__all__ = ["CASES", "build_document", "thumbnail_sources"]

# Flat gradients compress and decode far faster than a camera picture; grain makes up for it.
GRAIN_SIGMA: Final = 2.5
GALLERY_VIEWS: Final = ("mirrored", "wheel", "front_half", "rear_half")
FOOTER: Final = "Responda com o número."


@cache
def camera_like_avif(index: int, view: str = "side") -> bytes:
    """A 1920x1440 AVIF, the upload an app would have stored."""
    pixels = decode_photo(car_photo(index, view))[:, :, :3].astype(np.float32)
    grain = np.random.default_rng(index).normal(0, GRAIN_SIGMA, pixels.shape)
    noisy = np.clip(pixels + grain, 0, 255).astype(np.uint8)
    is_encoded, buffer = cv2.imencode(".avif", noisy)
    if not is_encoded:
        raise RuntimeError("OpenCV could not encode AVIF")
    return buffer.tobytes()


@cache
def source_photo(index: int, source: str, view: str = "side") -> bytes:
    photo = camera_like_avif(index, view)
    return photo_thumbnail(photo) if source == "thumb" else photo


def sourced_item(index: int, source: str) -> MuralItem:
    item = car_item(index % len(CARS), number=index + 1)
    return replace(item, photo=source_photo(index, source))


def gallery_document(source: str) -> Document:
    photos = [source_photo(0, source, view) for view in GALLERY_VIEWS]
    item = sourced_item(0, source)
    return product_gallery(
        replace(item, number=None),
        photos,
        FACTS,
        logo=store_logo(),
        focus=FOCUS,
        footer=FOOTER,
    )


def build_document(case: Case) -> tuple[Document, Canvas, Theme]:
    canvas = CHAT.hd() if case.hd else CHAT
    if case.scene == "gallery":
        return gallery_document(case.source), canvas, STORE_THEME
    items = [sourced_item(index, case.source) for index in range(case.items)]
    header = Header("Ofertas da semana", f"{case.items} carros", store_logo())
    layout = product_rows if case.scene == "rows" else product_grid
    return layout(header, items, focus=FOCUS, footer=FOOTER), canvas, STORE_THEME


def thumbnail_sources(count: int) -> list[bytes]:
    return [camera_like_avif(index) for index in range(count)]
