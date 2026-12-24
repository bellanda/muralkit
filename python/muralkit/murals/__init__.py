"""Ready-made murals. Each one is a pure function from items to a `Document`."""

from muralkit.murals.before_after import before_after
from muralkit.murals.comparison import ComparisonLine, product_comparison
from muralkit.murals.composed import CardGrid, FactList, FactTiles, Highlight, composed
from muralkit.murals.gallery import photo_sheet, product_gallery
from muralkit.murals.grid import GRID_MAX_ITEMS, product_grid
from muralkit.murals.link_preview import link_preview
from muralkit.murals.notice import notice
from muralkit.murals.poster import product_poster
from muralkit.murals.rows import ROWS_MAX_ITEMS, product_rows
from muralkit.murals.spotlight import product_spotlight
from muralkit.murals.summary import RankedLine, period_summary
from muralkit.murals.tiles import product_tiles

__all__ = [
    "GRID_MAX_ITEMS",
    "ROWS_MAX_ITEMS",
    "CardGrid",
    "ComparisonLine",
    "FactList",
    "FactTiles",
    "Highlight",
    "RankedLine",
    "before_after",
    "composed",
    "link_preview",
    "notice",
    "period_summary",
    "photo_sheet",
    "product_comparison",
    "product_gallery",
    "product_grid",
    "product_poster",
    "product_rows",
    "product_spotlight",
    "product_tiles",
]
