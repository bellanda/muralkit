# muralkit

Image murals for WhatsApp, Instagram and Messenger: product lists, photo sheets, posters and
notices as one JPEG. HTML/CSS drawn by a Rust engine ([takumi](https://crates.io/crates/takumi)),
photos prepared by OpenCV. No browser.

On a messaging channel, one mural is one message instead of twelve loose photos, and it is easier
to read on a phone than a text list.

## Install

Not on PyPI: install the wheel attached to the
[latest release](https://github.com/bellanda/muralkit/releases/latest).

```bash
uv add "muralkit @ https://github.com/bellanda/muralkit/releases/download/v0.1.0/muralkit-0.1.0-cp313-abi3-manylinux2014_x86_64.manylinux_2_17_x86_64.whl"
```

Python 3.13+. Wheels for Linux x86_64 and aarch64; elsewhere the sdist (same release) needs a Rust
toolchain, and so does `git+https://github.com/bellanda/muralkit`.

## Quickstart

```python
from pathlib import Path

from muralkit import LIGHT, Header, MuralItem, render_mural
from muralkit.murals import product_grid

photo = Path("car.jpg").read_bytes()  # JPEG, PNG, WebP or AVIF
items = [
    MuralItem("Vento Hatch", "R$ 42.900", ("1.0 · manual", "2020 · 58 mil km"), photo, number=1),
    MuralItem("Serra Sedan", "R$ 56.500", ("1.6 · automático", "2021 · 41 mil km"), number=2),
]
document = product_grid(Header("Ofertas da semana", "2 carros"), items, footer="Responda 1 ou 2.")
mural = render_mural(document, theme=LIGHT.with_accent("#1d5fd1"))

Path("mural.jpg").write_bytes(mural.data)
mural.timings  # milliseconds per stage
mural.unreadable_slots  # photos that did not open
```

[`examples/quickstart.py`](examples/quickstart.py) draws every mural with made-up data:
`python examples/quickstart.py <folder>`.

The few built-in labels ("Foto em breve", "Antes", "Depois") are in Brazilian Portuguese.

`render_mural` is blocking and CPU-bound, and releases the GIL: call it from a worker thread in an
async app. It never touches the network; you pass the photo bytes.

## Murals

All in `muralkit.murals`. Each is a pure function from your data to a `Document`.

| Mural | For |
| --- | --- |
| `product_grid` | list of products, the default (2 columns; an odd last item becomes a wide row) |
| `product_rows` | 9 or more products in one image |
| `product_tiles` | text over the photo |
| `product_spotlight` | one suggestion with alternatives |
| `product_gallery`, `photo_sheet` | one product in depth |
| `product_comparison` | 2 or 3 side by side |
| `product_poster` | carousel card, feed post, story |
| `notice` | visit confirmed, order received |
| `period_summary` | numbers of a day |
| `before_after` | service done |
| `link_preview` | `og:image` of a page |
| `composed` | anything else, from sections: `Highlight`, `FactList`, `FactTiles`, `CardGrid` |

Design rules:

- Nothing is specific to cars or dishes: map your rows to `MuralItem`.
- Need another arrangement? Use `composed`. `muralkit.blocks` and the CSS classes are internal and
  change without notice.
- Give every item of a list a `number`, so the reader can answer "3". Nothing is drawn over it.
- A price is never cut: it gets a smaller font or a second line. Names and lines end in an ellipsis.
- The smallest font is 34 px on a 1080 px canvas (about 12 pt with the image open).
- One accent color; the text over it is white or near black, whichever reads better.
- Characters the bundled fonts lack are dropped (emoji, Cyrillic) or simplified.
- A missing or broken photo shows a placeholder and never fails the mural.

## Canvases

| Canvas | Size | Use |
| --- | --- | --- |
| `CHAT` (default) | 1080 wide, height follows the content | chat |
| `SQUARE` | 1080x1080 | carousel card |
| `PORTRAIT` | 1080x1350 | feed |
| `STORY` | 1080x1920 | story |
| `LINK_PREVIEW` | 1200x630 | picture of a link (`link_preview` only) |

`canvas.hd()` renders at up to 2x, lowered to what fits in the side limit.

## Limits

- Output is at most 4096 px per side and 5 MB, the WhatsApp Cloud API limits.
- `MuralTooLargeError` when the content does not fit, raised before any photo is read. `ValueError`
  for a wrong call.
- Cut long lists with `split_evenly(items, GRID_MAX_ITEMS)`: `product_grid` holds 10 items and
  `product_rows` 14 (`ROWS_MAX_ITEMS`) even with the longest names.

## Untrusted input

Photos and texts may come from the public. Only JPEG, PNG, WebP and AVIF are accepted, the size in
the file header is checked before decoding (50 MP), texts are escaped and capped at 300 characters,
theme colors must be `#rrggbb`, and an engine panic is an ordinary `RuntimeError`.

## Performance

`bench/run.py` on an AMD Ryzen 7 8700G (WSL2, 14 threads), Python 3.13, synthetic photos,
one thread per mural. A shared server is slower: measure there.

| Mural | `photo_thumbnail()` copies: p50 / p95 | 1920x1440 AVIF: p50 / p95 | File |
| --- | --- | --- | --- |
| grid, 4 items | 35 / 36 ms | 328 / 330 ms | 195 KB |
| grid, 8 items | 63 / 67 ms | 646 / 657 ms | 350 KB |
| grid, 12 items | 91 / 94 ms | 934 / 975 ms | 506 KB |
| grid, 8 items HD (1620x3853) | 91 / 98 ms | 672 / 677 ms | 620 KB |

CPU time matches wall time: a mural uses one core. Decoding the AVIF dominates (camera photos cost
differently from the synthetic ones), so keep a `photo_thumbnail()` next to each original. With
thumbnails, 4 threads make about 50 eight-item murals per second and peak at 210 MB; from AVIF,
about 4 per second and 285 MB. First render of a process: about 80 ms.

## Development

```bash
uv sync --no-install-project
export PYO3_PYTHON=$PWD/.venv/bin/python        # the crate targets abi3-py313
uv run --no-sync maturin develop --release --uv # again after touching src/
cargo clippy --all-targets -- -D warnings
uv run --no-sync ruff check . && uv run --no-sync ruff format --check .
uv run --no-sync pytest -q
uv run --no-sync python bench/run.py            # this machine; bench/container.sh uses Docker
```

A `v*` tag builds the wheels and attaches them to the GitHub release (the package is not on PyPI).

- `takumi` is pinned with `=`: raw pixels enter through its `unstable` module, and minor releases
  move pixels.
- OpenCV returns 10 and 12-bit AVIF inside 16 bits without scaling; `decode_photo` handles it.
- OpenCV encodes the JPEG: libjpeg-turbo took 12 ms where the engine's encoder took 37 ms.

## License

MIT. The bundled Geist and Manrope fonts are under the SIL Open Font License 1.1.
