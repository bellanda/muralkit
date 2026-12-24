"""One row of the benchmark matrix, shared by every case provider.

A provider is a module with `CASES`, `build_document(case)` and `thumbnail_sources(count)`;
`cases.py` (synthetic data) is the default and `run.py --cases` takes any other.
"""

from dataclasses import dataclass
from typing import Final

# A full AVIF mural is several times slower; fewer rounds keep the run under a minute.
ROUNDS: Final = 24
AVIF_ROUNDS: Final = 6


@dataclass(frozen=True)
class Case:
    scene: str
    items: int
    source: str
    hd: bool = False
    threads: int = 1
    group: str = "single"

    @property
    def name(self) -> str:
        hd = "-hd" if self.hd else ""
        return f"{self.group}-{self.scene}{self.items}{hd}-{self.source}-t{self.threads}"

    @property
    def rounds(self) -> int:
        return AVIF_ROUNDS if self.source == "avif" else ROUNDS


SOURCES: Final = ("avif", "thumb")
CASES: Final = (
    *(Case("grid", items, source) for items in (4, 8, 12) for source in SOURCES),
    *(Case("grid", 8, source, hd=True) for source in SOURCES),
    Case("rows", 10, "thumb"),
    Case("gallery", 1, "thumb"),
    *(
        Case("grid", 8, source, threads=threads, group="concurrency")
        for source in SOURCES
        for threads in (1, 2, 4)
    ),
)
