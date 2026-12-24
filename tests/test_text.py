"""Store text is shown as written: escaped, without emoji, with every pt-BR character."""

from html import escape

import pytest
from factories import HEADER, make_item
from muralkit import render_mural
from muralkit._native import Renderer
from muralkit.blocks import MAX_TEXT_CHARS, text
from muralkit.engine import ASSETS, FONT_FILES, NATIVE_CACHE_BYTES, shared_renderer
from muralkit.murals import product_rows

PANGRAM = (
    "À noite, vovô Kowalsky vê o ímã cair no pé do pinguim queixoso e vovó põe açúcar no chá "
    "de tâmaras do jabuti feliz. AÇÃO ÇÕ ÁÀÂÃÉÊÍÓÔÕÚÜ áàâãéêíóôõúü 0123456789"
)
STORE_SYMBOLS = 'R$ · º ª – — “ ” " " \' % / + ( ) ! ? : ; , . & # @ °'
INJECTION = '<div style="height:900px">Gol</div><img src="slot-0">'


def missing(renderer: Renderer, family: str, value: str) -> list[str]:
    html = f"<div>{escape(value)}</div>"
    return renderer.missing_characters(html, f"div{{font-family:'{family}'}}", 1080)


@pytest.mark.parametrize("family", ["Geist", "Manrope"])
def test_fonts_cover_brazilian_text(family: str) -> None:
    # Only this family is registered, so no other font can hide a missing glyph.
    fonts = [(f, (ASSETS / "fonts" / name).read_bytes()) for f, name in FONT_FILES if f == family]
    alone = Renderer(fonts, NATIVE_CACHE_BYTES)

    assert missing(alone, family, PANGRAM + STORE_SYMBOLS) == []
    assert missing(shared_renderer(), family, PANGRAM + STORE_SYMBOLS) == []
    assert missing(alone, family, "漢") == ["漢"]


@pytest.mark.parametrize(
    ("raw", "shown"),
    [
        ("Oferta 🔥", "Oferta"),
        ("Família 👨‍👩‍👧 ok 👍🏽", "Família ok"),
        ("❤️ Brasil 🇧🇷", "Brasil"),
        ("ação ç õ © ® ™ 20°", "ação ç õ © ® ™ 20°"),
        ("  duas \n\t linhas ", "duas linhas"),
        ("𝐎𝐅𝐄𝐑𝐓𝐀 ① Ｇｏｌ", "OFERTA 1 Gol"),
        ("≥ 2020 → 2022", "&gt;= 2020 - 2022"),
        ("ac\u0327a\u0303o 45 m²", "ação 45 m²"),
        ("Привет Gol 漢", "Gol"),
        ("a\ud800b\x00c", "abc"),
        ("x" * 100_000, "x" * MAX_TEXT_CHARS + "…"),
        ("<b>A&B</b>", "&lt;b&gt;A&amp;B&lt;/b&gt;"),
    ],
)
def test_text_is_cleaned_and_escaped(raw: str, shown: str) -> None:
    assert text(raw) == shown


def test_html_in_a_title_is_drawn_literally() -> None:
    document = product_rows(HEADER, [make_item(title=INJECTION)])

    injected = render_mural(document)
    plain = render_mural(product_rows(HEADER, [make_item(title="Gol")]))

    assert '<div style="height:900px">' not in document.html
    assert document.slots == ()
    assert injected.height == plain.height
    assert injected.data != plain.data


def test_emoji_leaves_no_trace_on_the_picture() -> None:
    with_emoji = render_mural(product_rows(HEADER, [make_item(title="Gol 🔥")]))
    without = render_mural(product_rows(HEADER, [make_item(title="Gol")]))

    assert with_emoji.data == without.data
