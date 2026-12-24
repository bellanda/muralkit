"""Synthetic photos, items and one document per mural, shared by the suite."""

from collections.abc import Callable
from typing import Final

import cv2
import numpy as np
from muralkit import Document, Fact, Header, Metric, Mural, MuralItem
from muralkit.murals import (
    CardGrid,
    ComparisonLine,
    FactList,
    FactTiles,
    Highlight,
    RankedLine,
    before_after,
    composed,
    link_preview,
    notice,
    period_summary,
    photo_sheet,
    product_comparison,
    product_gallery,
    product_grid,
    product_poster,
    product_rows,
    product_spotlight,
    product_tiles,
)

HEADER: Final = Header("Ofertas", "Até R$ 50 mil")
FACTS: Final = (Fact("Câmbio", "Automático"), Fact("Ano", "2022/2023"))


def encode(image: np.ndarray, extension: str = ".png") -> bytes:
    is_encoded, buffer = cv2.imencode(extension, image)
    assert is_encoded
    return buffer.tobytes()


def solid_photo(bgr: tuple[int, int, int] = (40, 90, 200)) -> bytes:
    return encode(np.full((300, 400, 3), bgr, dtype=np.uint8), ".jpg")


def noise_photo(seed: int = 0) -> bytes:
    pixels = np.random.default_rng(seed).integers(0, 256, (600, 800, 3), dtype=np.uint8)
    return encode(pixels, ".jpg")


def make_item(
    title: str = "Fiat Argo",
    photo: bytes | None = None,
    number: int | None = 1,
    badge: str | None = "Novo",
    price: str | None = "R$ 50.000",
) -> MuralItem:
    lines = ("1.0 · manual", "2022 · 30 mil km")
    return MuralItem(title, price, lines, photo, number, badge)


def decode(mural: Mural) -> np.ndarray:
    image = cv2.imdecode(np.frombuffer(mural.data, np.uint8), cv2.IMREAD_COLOR)
    assert image is not None
    return image


def document_of(name: str, photo: bytes | None = None) -> Document:
    """A small but complete document of the mural called `name` in `muralkit.murals`."""
    item = make_item(photo=photo)
    pictures = [photo or b""] * 3
    builders: dict[str, Callable[[], Document]] = {
        "before_after": lambda: before_after(HEADER, pictures[0], pictures[1], FACTS),
        "composed": lambda: composed(
            HEADER,
            [
                Highlight("R$ 1.200,00", "Total"),
                FactTiles(FACTS),
                FactList(FACTS, title="Peças", total="R$ 860,00"),
                CardGrid([item] * 3),
            ],
            footer="Fale com a loja",
        ),
        "link_preview": lambda: link_preview(HEADER, pictures[0], badge="Vagas abertas"),
        "notice": lambda: notice(HEADER, FACTS, highlight="Sábado, 10h30", photo=photo),
        "period_summary": lambda: period_summary(
            HEADER, [Metric("Vendas", "12", "3 a mais")], [RankedLine("Ana", "7", 0.7)]
        ),
        "photo_sheet": lambda: photo_sheet(HEADER, pictures),
        "product_comparison": lambda: product_comparison(
            HEADER, [item, item], [ComparisonLine("Ano", ("2022", "2023"), best=1)]
        ),
        "product_gallery": lambda: product_gallery(item, pictures, FACTS),
        "product_grid": lambda: product_grid(HEADER, [item] * 3),
        "product_poster": lambda: product_poster(item),
        "product_rows": lambda: product_rows(HEADER, [item] * 3),
        "product_spotlight": lambda: product_spotlight(HEADER, item, [item] * 2),
        "product_tiles": lambda: product_tiles(HEADER, [item] * 2),
    }
    return builders[name]()
