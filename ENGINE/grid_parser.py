"""Parse grid spacing expressions into millimetre bay lengths and cumulative coordinates."""
from __future__ import annotations
import re

_TOKEN = re.compile(r"^\s*(?:(\d+)\s*@\s*)?(\d+(?:\.\d+)?)\s*(mm|m)?\s*$", re.I)

def parse_grid_expression(expression: str, default_unit: str = "m") -> list[float]:
    """
    Examples:
      '2@5m + 4@6m + 2@5m' -> [5000, 5000, 6000, 6000, 6000, 6000, 5000, 5000]
      '9000 + 9000 + 9000' with default_unit='mm' -> [9000, 9000, 9000]
    Returns bay lengths in mm.
    """
    if not expression or not expression.strip():
        raise ValueError("Grid expression is empty.")
    parts = re.split(r"\s*\+\s*", expression.strip())
    bays: list[float] = []
    for part in parts:
        match = _TOKEN.match(part)
        if not match:
            raise ValueError(f"Cannot parse grid segment: {part!r}")
        count = int(match.group(1) or 1)
        value = float(match.group(2))
        unit = (match.group(3) or default_unit).lower()
        length_mm = value * (1000 if unit == "m" else 1)
        if count < 1 or length_mm <= 0:
            raise ValueError(f"Invalid grid segment: {part!r}")
        bays.extend([length_mm] * count)
    return bays

def cumulative_grid_coordinates(bay_lengths_mm: list[float], origin_mm: float = 0.0) -> list[float]:
    coords = [float(origin_mm)]
    for bay in bay_lengths_mm:
        if bay <= 0:
            raise ValueError("Every grid bay must be positive.")
        coords.append(coords[-1] + float(bay))
    return coords

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("expression")
    parser.add_argument("--unit", choices=["m", "mm"], default="m")
    args = parser.parse_args()
    bays = parse_grid_expression(args.expression, args.unit)
    coords = cumulative_grid_coordinates(bays)
    print("Bay lengths (mm):", bays)
    print("Grid coordinates (mm):", coords)
    print("Overall length (mm):", coords[-1])
