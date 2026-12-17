"""Evidence records and coordinate transforms shared by all audit modules.

Every value the audit reports carries a status label from CLAUDE.md:
SOURCE / APPROVED / DEFAULT / INFERRED / UNRESOLVED.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any

PT_PER_MM = 72.0 / 25.4


class Status(str, Enum):
    SOURCE = "SOURCE"
    APPROVED = "APPROVED"
    DEFAULT = "DEFAULT"
    INFERRED = "INFERRED"
    UNRESOLVED = "UNRESOLVED"


@dataclass(frozen=True)
class BBox:
    """Axis-aligned box in *paper* millimetres, origin top-left of the PDF page."""

    x0: float
    y0: float
    x1: float
    y1: float

    @classmethod
    def from_points(cls, rect: Any) -> "BBox":
        """Build from a PyMuPDF Rect / 4-tuple in PDF points."""
        x0, y0, x1, y1 = (rect.x0, rect.y0, rect.x1, rect.y1) if hasattr(rect, "x0") else rect
        return cls(x0 / PT_PER_MM, y0 / PT_PER_MM, x1 / PT_PER_MM, y1 / PT_PER_MM)

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2

    def rounded(self, nd: int = 2) -> list[float]:
        return [round(v, nd) for v in (self.x0, self.y0, self.x1, self.y1)]


@dataclass
class Evidence:
    """One extracted or derived value with provenance."""

    key: str
    value: Any
    unit: str | None
    status: Status
    page: int | None
    method: str
    confidence: float
    bbox_paper_mm: list[float] | None = None
    note: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status.value
        return d


@dataclass(frozen=True)
class PaperToModel:
    """Paper-mm (y down) -> model-mm (y up) transform for one sheet.

    model_x = (paper_x - origin_x) * scale + offset_x
    model_y = (origin_y - paper_y) * scale + offset_y
    """

    scale: float
    origin_x: float
    origin_y: float
    offset_x: float = 0.0
    offset_y: float = 0.0

    def point(self, px: float, py: float) -> tuple[float, float]:
        return (
            (px - self.origin_x) * self.scale + self.offset_x,
            (self.origin_y - py) * self.scale + self.offset_y,
        )

    def bbox(self, b: BBox) -> dict[str, float]:
        x0, y1 = self.point(b.x0, b.y0)
        x1, y0 = self.point(b.x1, b.y1)
        return {"x0": round(x0), "y0": round(y0), "x1": round(x1), "y1": round(y1),
                "width": round(x1 - x0), "depth": round(y1 - y0)}
