"""Typed, CAD-neutral production-building model (millimetres, x east / y north)."""
from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class Status(str, Enum):
    SOURCE = "SOURCE"
    APPROVED = "APPROVED"
    DEFAULT = "DEFAULT"
    INFERRED = "INFERRED"
    UNRESOLVED = "UNRESOLVED"


class Tracked(BaseModel):
    """Anything drawn: carries its own status and the register items that gate it."""

    status: Status
    register_refs: list[str] = Field(default_factory=list)
    effective_status: Status | None = None   # filled by loader.apply_register

    def eff(self) -> Status:
        return self.effective_status or self.status


class GridLine(BaseModel):
    label: str
    coord_mm: float


class GridAxis(Tracked):
    axis: Literal["x", "y"]
    expression_mm: str
    lines: list[GridLine]

    @model_validator(mode="after")
    def _ascending_unique(self) -> "GridAxis":
        c = [l.coord_mm for l in self.lines]
        if c != sorted(c) or len(set(c)) != len(c):
            raise ValueError(f"Grid {self.axis} coordinates must be strictly ascending")
        labels = [l.label for l in self.lines]
        if len(set(labels)) != len(labels):
            raise ValueError(f"Grid {self.axis} labels must be unique")
        return self

    @property
    def coords(self) -> list[float]:
        return [l.coord_mm for l in self.lines]


class SteelProfile(BaseModel):
    depth_mm: float = 300
    flange_mm: float = 200
    tw_mm: float = 6
    tf_mm: float = 8
    web_axis: Literal["x", "y"] = "y"      # direction the web runs in plan

    @model_validator(mode="after")
    def _sane(self) -> "SteelProfile":
        if not (0 < self.tw_mm < self.flange_mm and 0 < 2 * self.tf_mm < self.depth_mm):
            raise ValueError("Steel profile dimensions are inconsistent")
        return self

    @property
    def plan_extent(self) -> tuple[float, float]:
        """(x, y) bounding size in plan."""
        return (self.flange_mm, self.depth_mm) if self.web_axis == "y" else (self.depth_mm, self.flange_mm)


class Column(Tracked):
    id: str
    grid: tuple[str, str]
    x_mm: float
    y_mm: float
    kind: Literal["CONCRETE", "STEEL_H"]
    size_mm: tuple[float, float] = (300, 300)          # concrete only
    profile: SteelProfile | None = None                # steel only

    @property
    def plan_extent(self) -> tuple[float, float]:
        return self.profile.plan_extent if self.kind == "STEEL_H" and self.profile else self.size_mm


class Wall(Tracked):
    id: str
    side: Literal["north", "south", "east", "west"]
    start_mm: tuple[float, float]
    end_mm: tuple[float, float]
    thickness_mm: float

    @model_validator(mode="after")
    def _axis_aligned(self) -> "Wall":
        (x0, y0), (x1, y1) = self.start_mm, self.end_mm
        if not (x0 == x1 or y0 == y1):
            raise ValueError(f"{self.id}: only axis-aligned walls are supported")
        if self.length_mm <= 0 or self.thickness_mm <= 0:
            raise ValueError(f"{self.id}: non-positive length or thickness")
        return self

    @property
    def length_mm(self) -> float:
        (x0, y0), (x1, y1) = self.start_mm, self.end_mm
        return abs(x1 - x0) + abs(y1 - y0)

    @property
    def along_x(self) -> bool:
        return self.start_mm[1] == self.end_mm[1]


class Marker(BaseModel):
    """A point the drawing must flag (missing column, unresolved opening...)."""

    x_mm: float
    y_mm: float
    text: str
    register_refs: list[str]


class ProductionBuilding(BaseModel):
    grid_x: GridAxis
    grid_y: GridAxis
    columns: list[Column]
    walls: list[Wall]
    markers: list[Marker] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)

    def drawn(self) -> list[Tracked]:
        return [self.grid_x, self.grid_y, *self.columns, *self.walls]
