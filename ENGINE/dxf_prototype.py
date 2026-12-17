"""
Minimal DXF prototype. Creates a grid, columns and a simple rectangular wall outline.
This is a geometry test harness, not a complete factory drawing generator.
"""
from __future__ import annotations
import json
from pathlib import Path
import ezdxf
from grid_parser import parse_grid_expression, cumulative_grid_coordinates

def ensure_layer(doc, name, color, lineweight):
    if name not in doc.layers:
        doc.layers.new(name, dxfattribs={"color": color, "lineweight": lineweight})

def build_prototype(model_path: str, output_path: str):
    model = json.loads(Path(model_path).read_text(encoding="utf-8"))
    bldg = model["production_building"]
    gx = bldg["grid_x"]
    gy = bldg["grid_y"]
    if not gx.get("expression") or not gy.get("expression"):
        raise ValueError("Approved grid_x.expression and grid_y.expression are required.")
    x_bays = parse_grid_expression(gx["expression"], gx.get("unit", "m"))
    y_bays = parse_grid_expression(gy["expression"], gy.get("unit", "m"))
    xs = cumulative_grid_coordinates(x_bays)
    ys = cumulative_grid_coordinates(y_bays)

    doc = ezdxf.new("R2018")
    msp = doc.modelspace()
    ensure_layer(doc, "A-GRID", 8, 13)
    ensure_layer(doc, "S-COLUMN", 1, 35)
    ensure_layer(doc, "A-WALL", 7, 35)
    ensure_layer(doc, "A-TEXT", 7, 18)
    ensure_layer(doc, "A-DIMS", 3, 18)

    x_min, x_max, y_min, y_max = xs[0], xs[-1], ys[0], ys[-1]
    for i, x in enumerate(xs):
        msp.add_line((x, y_min - 3000), (x, y_max + 3000), dxfattribs={"layer": "A-GRID"})
        msp.add_circle((x, y_min - 4200), 350, dxfattribs={"layer": "A-GRID"})
        msp.add_text(str(i + 1), dxfattribs={"layer": "A-TEXT", "height": 250}).set_placement((x - 80, y_min - 4280))
    for j, y in enumerate(ys):
        msp.add_line((x_min - 3000, y), (x_max + 3000, y), dxfattribs={"layer": "A-GRID"})
        msp.add_circle((x_min - 4200, y), 350, dxfattribs={"layer": "A-GRID"})
        msp.add_text(chr(65 + j), dxfattribs={"layer": "A-TEXT", "height": 250}).set_placement((x_min - 4280, y - 80))

    col = bldg.get("column_system", {})
    col_type = col.get("type", "UNRESOLVED")
    if col_type == "CONCRETE":
        sx, sy = col.get("size_mm", [300, 300])
    elif col_type == "STEEL":
        sx, sy = col.get("plan_envelope_mm", [200, 300])
    else:
        raise ValueError("Set column_system.type to CONCRETE or STEEL after approval.")
    for x in xs:
        for y in ys:
            msp.add_lwpolyline([
                (x-sx/2, y-sy/2), (x+sx/2, y-sy/2),
                (x+sx/2, y+sy/2), (x-sx/2, y+sy/2)
            ], close=True, dxfattribs={"layer": "S-COLUMN"})

    wall_t = float(bldg.get("external_wall", {}).get("thickness_mm", 200))
    # Prototype uses a simple double-line perimeter. Real production code must trim
    # each wall span to column faces and resolve openings/corners from approved data.
    msp.add_lwpolyline([(x_min, y_min), (x_max, y_min), (x_max, y_max), (x_min, y_max)],
                       close=True, dxfattribs={"layer": "A-WALL"})
    msp.add_lwpolyline([(x_min+wall_t, y_min+wall_t), (x_max-wall_t, y_min+wall_t),
                        (x_max-wall_t, y_max-wall_t), (x_min+wall_t, y_max-wall_t)],
                       close=True, dxfattribs={"layer": "A-WALL"})

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(output_path)
    return {"output": output_path, "x_grid_count": len(xs), "y_grid_count": len(ys),
            "overall_x_mm": x_max-x_min, "overall_y_mm": y_max-y_min}

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="../DATA/project_model.json")
    p.add_argument("--out", default="../OUTPUT/DXF/grid_column_wall_prototype.dxf")
    args = p.parse_args()
    print(build_prototype(args.model, args.out))
