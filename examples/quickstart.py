"""One image of every mural, from a car store that does not exist and photos drawn in code.

python examples/quickstart.py <output folder>
"""

import sys
from collections.abc import Sequence
from dataclasses import replace
from functools import cache
from pathlib import Path
from typing import Final

import cv2
import numpy as np
from muralkit import (
    LIGHT,
    SQUARE,
    STORY,
    Canvas,
    Document,
    Fact,
    Focus,
    Header,
    Metric,
    MuralItem,
    render_mural,
)
from muralkit.murals import (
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

STORE_THEME: Final = LIGHT.with_accent("#1d5fd1")
FOCUS: Final = Focus(0.5, 0.6)
PHOTO_WIDTH: Final = 1920
PHOTO_HEIGHT: Final = 1440
GROUND_TOP: Final = 940
RAISE_PX: Final = 340
STORE_BADGE_BGR: Final = (209, 95, 29)
ASK: Final = "Gostou de algum? Responda com o número."

# Name, price, version line, year and mileage line, paint color (BGR).
CARS: Final = (
    ("Vento Hatch", "R$ 42.900", "1.0 · manual", "2020 · 58 mil km", (52, 52, 196)),
    ("Serra Sedan", "R$ 56.500", "1.6 · automático", "2021 · 41 mil km", (140, 84, 32)),
    ("Lume Compact", "R$ 38.700", "1.0 · manual", "2019 · 72 mil km", (48, 168, 232)),
    ("Atlas SUV", "R$ 89.900", "2.0 · automático", "2022 · 29 mil km", (70, 70, 74)),
    ("Brisa Hatch", "R$ 47.300", "1.3 · manual", "2021 · 35 mil km", (112, 132, 40)),
    ("Porto Wagon", "R$ 61.800", "1.8 · automático", "2020 · 49 mil km", (188, 188, 192)),
    ("Duna Pickup", "R$ 98.400", "2.4 diesel · 4x4", "2022 · 33 mil km", (34, 110, 214)),
    ("Nimbus Sedan", "R$ 72.000", "1.5 turbo · automático", "2023 · 18 mil km", (228, 228, 224)),
)
FACTS: Final = (
    Fact("Ano", "2020/2021"),
    Fact("Quilometragem", "58.200 km"),
    Fact("Câmbio", "Manual"),
    Fact("Combustível", "Flex"),
)


def encode_image(image: np.ndarray, extension: str = ".jpg") -> bytes:
    is_encoded, buffer = cv2.imencode(extension, image)
    if not is_encoded:
        raise RuntimeError(f"OpenCV could not encode {extension!r}")
    return buffer.tobytes()


def vertical_gradient(height: int, top: tuple, bottom: tuple) -> np.ndarray:
    steps = np.linspace(0, 1, height)[:, None]
    column = np.array(top) * (1 - steps) + np.array(bottom) * steps
    return np.repeat(column[:, None, :], PHOTO_WIDTH, axis=1).astype(np.uint8)


def backdrop() -> np.ndarray:
    sky = vertical_gradient(GROUND_TOP, (214, 172, 122), (240, 232, 222))
    ground = vertical_gradient(PHOTO_HEIGHT - GROUND_TOP, (128, 128, 130), (78, 76, 74))
    return np.vstack([sky, ground])


def polygon(image: np.ndarray, points: Sequence[tuple[int, int]], color: tuple) -> None:
    cv2.fillPoly(image, [np.array(points, dtype=np.int32)], color, cv2.LINE_AA)


def draw_wheel(image: np.ndarray, center: tuple[int, int]) -> None:
    for radius, color in ((165, (26, 24, 24)), (105, (196, 196, 200)), (34, (90, 88, 88))):
        cv2.circle(image, center, radius, color, cv2.FILLED, cv2.LINE_AA)
    for angle in range(0, 360, 60):
        end = cv2.ellipse2Poly(center, (92, 92), 0, angle, angle, 1)[0]
        cv2.line(image, center, (int(end[0]), int(end[1])), (90, 88, 88), 18, cv2.LINE_AA)


def draw_body(image: np.ndarray, paint: tuple) -> None:
    roof = [(560, 800), (740, 520), (1220, 520), (1470, 800)]
    polygon(image, roof, paint)
    polygon(image, [(650, 780), (780, 570), (975, 570), (975, 780)], (92, 66, 48))
    polygon(image, [(1025, 570), (1195, 570), (1370, 780), (1025, 780)], (92, 66, 48))
    body = [(250, 870), (330, 790), (1500, 780), (1700, 870), (1700, 1040), (250, 1040)]
    polygon(image, body, paint)
    shade = tuple(int(channel * 0.72) for channel in paint)
    polygon(image, [(250, 985), (1700, 985), (1700, 1040), (250, 1040)], shade)
    cv2.line(image, (1000, 800), (1000, 980), shade, 7, cv2.LINE_AA)
    cv2.ellipse(image, (1665, 900), (30, 52), 0, 0, 360, (170, 232, 255), cv2.FILLED, cv2.LINE_AA)


def side_view(paint: tuple) -> np.ndarray:
    image = backdrop()
    cv2.ellipse(image, (975, 1185), (820, 55), 0, 0, 360, (58, 56, 55), cv2.FILLED, cv2.LINE_AA)
    draw_body(image, paint)
    for center_x in (550, 1400):
        draw_wheel(image, (center_x, 1040))
    return image


def close_up(image: np.ndarray, left: int, top: int, width: int) -> np.ndarray:
    height = width * PHOTO_HEIGHT // PHOTO_WIDTH
    window = image[top : top + height, left : left + width]
    return cv2.resize(window, (PHOTO_WIDTH, PHOTO_HEIGHT), interpolation=cv2.INTER_CUBIC)


def raise_subject(image: np.ndarray) -> np.ndarray:
    """Moves the car up, so that the text `product_tiles` lays over the bottom does not hide it."""
    shift = np.float32([[1, 0, 0], [0, 1, -RAISE_PX]])
    size = (PHOTO_WIDTH, PHOTO_HEIGHT)
    return cv2.warpAffine(image, shift, size, borderMode=cv2.BORDER_REPLICATE)


@cache
def car_photo(index: int, view: str = "side") -> bytes:
    """A 4:3 "photo" of `CARS[index]`; the other views are derived from the side one."""
    image = side_view(CARS[index % len(CARS)][4])
    windows = {
        "wheel": (260, 750, 600),
        "front_half": (880, 440, 920),
        "rear_half": (180, 440, 920),
        "windows": (560, 430, 880),
    }
    if view == "raised":
        return encode_image(raise_subject(image))
    if view == "mirrored":
        return encode_image(cv2.flip(image, 1))
    return encode_image(image if view == "side" else close_up(image, *windows[view]))


def scratched_photo(index: int) -> bytes:
    """The "before" of a service: the same car, dusty and scratched."""
    image = cv2.imdecode(np.frombuffer(car_photo(index), np.uint8), cv2.IMREAD_COLOR)
    dusty = cv2.addWeighted(image, 0.72, np.full_like(image, (92, 120, 140)), 0.28, 0)
    for offset in range(0, 130, 26):
        start, end = (1080 + offset, 850 + offset // 2), (1260 + offset, 930 + offset // 3)
        cv2.line(dusty, start, end, (222, 226, 230), 6, cv2.LINE_AA)
    return encode_image(dusty)


@cache
def store_logo() -> bytes:
    image = np.full((208, 500, 3), STORE_BADGE_BGR, dtype=np.uint8)
    for text, y, scale in (("EXEMPLO", 108, 2.6), ("MOTORS", 172, 1.5)):
        width = cv2.getTextSize(text, cv2.FONT_HERSHEY_DUPLEX, scale, 4)[0][0]
        origin = ((500 - width) // 2, y)
        cv2.putText(
            image, text, origin, cv2.FONT_HERSHEY_DUPLEX, scale, (255, 255, 255), 4, cv2.LINE_AA
        )
    return encode_image(image, ".png")


def car_item(index: int, number: int | None = None) -> MuralItem:
    name, price, version, history, _ = CARS[index]
    return MuralItem(name, price, (version, history), car_photo(index), number)


def numbered_cars(count: int) -> list[MuralItem]:
    return [car_item(index, index + 1) for index in range(count)]


def list_documents() -> dict[str, Document]:
    logo = store_logo()
    four = [replace(car, photo=car_photo(i, "raised")) for i, car in enumerate(numbered_cars(4))]
    hero, *others = numbered_cars(3)
    return {
        "grid": product_grid(
            Header("Ofertas da semana", "6 carros", logo),
            numbered_cars(6),
            focus=FOCUS,
            footer=ASK,
        ),
        "rows": product_rows(
            Header("Estoque", "8 carros", logo), numbered_cars(8), focus=FOCUS, footer=ASK
        ),
        "tiles": product_tiles(Header("Chegaram agora", None, logo), four, focus=FOCUS, footer=ASK),
        "spotlight": product_spotlight(
            Header("Separamos para você", "Até R$ 60 mil", logo),
            hero,
            others,
            focus=FOCUS,
            footer=ASK,
        ),
    }


def one_car_documents() -> dict[str, Document]:
    item = car_item(0)
    views = [car_photo(0, view) for view in ("mirrored", "wheel", "front_half", "rear_half")]
    extra = [car_photo(0, view) for view in ("windows", "rear_half", "mirrored", "wheel")]
    offer = "Quer agendar uma visita? Responda aqui."
    cars = numbered_cars(2)
    lines = [
        ComparisonLine("Ano", ("2020", "2021")),
        ComparisonLine("Quilometragem", ("58 mil km", "41 mil km"), best=1),
        ComparisonLine("Câmbio", ("Manual", "Automático")),
    ]
    return {
        "gallery": product_gallery(
            item, views, FACTS, logo=store_logo(), focus=FOCUS, footer=offer
        ),
        "photo_sheet": photo_sheet(
            Header(item.title, "Mais fotos", store_logo()), extra, footer=offer
        ),
        "comparison": product_comparison(
            Header("Qual combina com você?", "Lado a lado", store_logo()),
            cars,
            lines,
            focus=FOCUS,
            footer="Responda 1 ou 2.",
        ),
    }


def service_quote() -> Document:
    return composed(
        Header("Orçamento para aprovar", "Vento Hatch · 2020/2021"),
        [
            Highlight("R$ 1.240,00", "Total do orçamento"),
            FactTiles(FACTS),
            FactList(
                [Fact("Troca de óleo e filtro", "R$ 180,00"), Fact("Alinhamento", "R$ 200,00")],
                title="Serviços",
                total="R$ 380,00",
            ),
            FactList([Fact("4x Pneu 185/60 R15", "R$ 860,00")], title="Peças", total="R$ 860,00"),
        ],
        footer="Válido até 15/01.",
    )


def visit_notice() -> Document:
    return notice(
        Header("Visita marcada", None, store_logo()),
        [Fact("Carro", "Vento Hatch 2020"), Fact("Quem atende", "Alex")],
        highlight="Sábado, 10h30",
        highlight_note="Na loja Exemplo Motors",
        photo=car_photo(0),
        focus=FOCUS,
        footer="Precisa mudar o horário? Avise por aqui.",
    )


def day_summary() -> Document:
    return period_summary(
        Header("Resumo do dia", "Exemplo Motors", store_logo()),
        [
            Metric("Conversas novas", "24", "5 a mais que ontem"),
            Metric("Visitas marcadas", "6", "2 para sábado"),
            Metric("Resposta média", "3 min", "ontem foram 7 min"),
            Metric("Vendas", "2", "R$ 99.400"),
        ],
        [
            RankedLine("Vento Hatch", "9 pedidos", 1.0),
            RankedLine("Serra Sedan", "6 pedidos", 0.67),
            RankedLine("Atlas SUV", "4 pedidos", 0.44),
        ],
        ranking_title="Mais procurados",
    )


def service_done() -> Document:
    return before_after(
        Header("Serviço concluído", "Polimento da lateral", store_logo()),
        scratched_photo(1),
        car_photo(1),
        [Fact("Prazo", "1 dia"), Fact("Valor", "R$ 380,00")],
        focus=FOCUS,
        footer="O carro já pode ser retirado.",
    )


def event_documents() -> dict[str, Document]:
    return {
        "composed": service_quote(),
        "notice": visit_notice(),
        "period_summary": day_summary(),
        "before_after": service_done(),
        "link_preview": link_preview(
            Header("Feirão de sábado na Exemplo Motors", "14 de março · Centro", store_logo()),
            car_photo(3),
            badge="Entrada livre",
            focus=FOCUS,
        ),
    }


def poster_documents() -> dict[str, tuple[Document, Canvas]]:
    call = "Chame e agende sua visita"
    posters = (("poster_square", SQUARE), ("poster_story", STORY))
    return {
        name: (
            product_poster(car_item(1), canvas, logo=store_logo(), footer=call, focus=FOCUS),
            canvas,
        )
        for name, canvas in posters
    }


def main(output: str) -> None:
    folder = Path(output)
    folder.mkdir(parents=True, exist_ok=True)
    documents = {**list_documents(), **one_car_documents(), **event_documents()}
    jobs = {name: (document, document.canvas) for name, document in documents.items()}
    for name, (document, canvas) in {**jobs, **poster_documents()}.items():
        mural = render_mural(document, canvas, STORE_THEME)
        if mural.unreadable_slots:
            raise RuntimeError(f"{name}: unreadable photos {mural.unreadable_slots!r}")
        (folder / f"{name}.jpg").write_bytes(mural.data)
        size = f"{mural.width}x{mural.height}"
        sys.stdout.write(f"{name:16s} {size:>10} {len(mural.data) // 1024:5d} KB\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
