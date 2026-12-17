"""PROPOSED drafting standard for Stage-2 prototypes.

No DWG/DWT template has been supplied (register A-022 / A-090), so every value
here is a placeholder to be replaced by the template's layers, colours,
lineweights, hatch patterns and dimension style. Keep all of it in this one file.
"""
from __future__ import annotations

from dataclasses import dataclass

STANDARD_STATUS = "INFERRED"            # becomes APPROVED only via template / A-022
STANDARD_REGISTER_REFS = ["A-022", "A-092"]


@dataclass(frozen=True)
class LayerSpec:
    name: str
    color: int          # ACI
    lineweight: int     # 1/100 mm
    linetype: str = "Continuous"
    plot: bool = True


LAYERS: dict[str, LayerSpec] = {s.name: s for s in [
    LayerSpec("S-GRID", 1, 18, "CENTER"),
    LayerSpec("S-GRID-BUBL", 1, 25),
    LayerSpec("S-GRID-IDEN", 7, 25),
    LayerSpec("S-GRID-DIMS", 3, 18),
    LayerSpec("S-COLS-CONC", 7, 50),
    LayerSpec("S-COLS-CONC-PATT", 8, 9),
    LayerSpec("S-COLS-STEL", 5, 50),
    LayerSpec("S-COLS-STEL-PATT", 5, 9),
    LayerSpec("A-WALL-EXTR", 7, 35),
    LayerSpec("A-WALL-EXTR-PATT", 8, 9),
    LayerSpec("Z-STATUS", 6, 25),            # unresolved markers / notes (review only)
    LayerSpec("Z-WATERMARK", 6, 50),
]}

# Annotation sized for the source plot scale 1/500 (A-092 unresolved).
ANNOTATION_SCALE = 500
PAPER = {
    "bubble_radius": 4.0,         # mm on paper
    "bubble_text": 3.5,
    "dim_text": 2.0,              # 3600 bay = 7.2 mm on paper at 1/500; 2.5 mm text does not fit
    "status_text": 2.5,
    "watermark_text": 10.0,
    "grid_overrun": 8.0,          # grid line extension beyond outer dims
    "dim_offset_1": 10.0,         # first chain from building face
    "dim_offset_2": 18.0,         # overall dimension
    "linetype_pattern": 20.0,     # target CENTER pattern length on paper
}
# (pattern, scale in model units). ANSI31 x25 -> ~80 mm line spacing in a 200 mm wall.
WALL_HATCH = ("ANSI31", 25.0)     # source shows diagonal wall hatch
CONC_HATCH = ("AR-CONC", 1.5)
STEEL_HATCH = ("SOLID", 1.0)
DIMSTYLE = "FC-PROTO-500"
TEXTSTYLE = "FC-ARIAL"
TEXT_FONT = "arial.ttf"
APPID = "FACTORYCAD"


def model(paper_mm: float) -> float:
    """Paper millimetres -> model millimetres at the annotation scale."""
    return paper_mm * ANNOTATION_SCALE
