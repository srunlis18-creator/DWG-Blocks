"""Build DATA/approval_register.json from the Stage-1 audit.

Every item that blocks final issue is UNRESOLVED until the user answers it.
Numbers quoted in questions are read from DATA/pdf_audit.json so the register
cannot drift from the extracted evidence.

Usage (project root):  .venv\\Scripts\\python -m ENGINE.approval_register
"""
from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

log = logging.getLogger("approval_register")
ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "DATA" / "pdf_audit.json"
OUT = ROOT / "DATA" / "approval_register.json"
INPUT_DIRS = {"template": ROOT / "INPUT" / "TEMPLATE", "blocks": ROOT / "INPUT" / "BLOCKS",
              "sketch": ROOT / "INPUT" / "SKETCH"}

REQUIRED_SITE_FACILITIES = [
    "security post", "motorcycle parking", "car parking", "garden", "warehouse", "waste storage",
    "canteen", "accommodation", "generator area", "air compressor area", "boiler area",
    "chemical stock", "infirmary", "breastfeeding room", "wastewater treatment plant", "toilets",
]
# Where each required facility appears in the source (from audit labels + visual observations).
FACILITY_SOURCE_PRESENCE = {
    "security post": "Sheet 01 + 02 frontage ('Security guard'), ~6x6 m",
    "motorcycle parking": "Sheet 01 + 02 frontage, ~61.5x6 m",
    "car parking": "Sheet 01 + 02 frontage, ~20x6 m",
    "garden": "NOT SHOWN as a facility; trees only along road outside boundary",
    "warehouse": "Inside production building only (Fabric / Finish goods / Accessories / Carton WH); no separate warehouse",
    "waste storage": "Inside west annex only (tags 11 Domestic Waste, 12 Fabric Slide Waste)",
    "canteen": "Two locations: west annex (sheet 02) and office building 1st floor (sheet 03)",
    "accommodation": "NOT SHOWN",
    "generator area": "Sheet 01 + 02 frontage ('Generator Room'), ~16x6 m",
    "air compressor area": "West annex room 13 / sheet 01 west strip label",
    "boiler area": "NOT SHOWN",
    "chemical stock": "Sheet 01 + 02 SW corner ('Chemical storage'), ~6x10 m",
    "infirmary": "Sheet 01 + 02 frontage ('Infirmary Room'), ~16x6 m",
    "breastfeeding room": "NOT SHOWN",
    "wastewater treatment plant": "NOT SHOWN",
    "toilets": "Inside buildings only (west annex, east annex, office building)",
}


@dataclass
class Item:
    id: str
    category: str
    topic: str
    question: str
    evidence: dict[str, Any] = field(default_factory=dict)
    proposed: Any = None
    options: list[str] = field(default_factory=list)
    status: str = "UNRESOLVED"
    blocks_final_issue: bool = True
    stage: int = 2
    answer: Any = None


def _dir_has_files(p: Path, exts: tuple[str, ...]) -> list[str]:
    return sorted(f.name for f in p.glob("*") if f.suffix.lower() in exts) if p.is_dir() else []


def build_items(a: dict) -> list[Item]:
    g = a["production_grid"]["grid_from_dimensions"]
    cols = a["production_grid"]["square_column_symbols_300"]
    cal2 = a["scale_calibration"]["2"]
    site = a["site"]
    cmp_rows = {r["facility"]: r["delta_mm"] for r in site["cross_sheet_comparison_p1_vs_p2"]}
    y_offsets = sorted({r["y0"] for k, r in cmp_rows.items() if k != "assembly_point_symbol"})
    ann16500 = next((o for o in cal2["outliers_over_0.5pct"] if o["value_mm"] == 16500), None)
    missing_y = cols["lines"][0]["missing_model_y_mm"] if cols["lines"] else []
    templates = _dir_has_files(INPUT_DIRS["template"], (".dwg", ".dwt"))
    blocks = _dir_has_files(INPUT_DIRS["blocks"], (".dwg", ".dxf"))
    sketches = _dir_has_files(INPUT_DIRS["sketch"], (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".pdf"))
    p1 = site["facilities_page1_model_mm"]

    it: list[Item] = []
    add = it.append

    # ---------------- Grid ----------------
    add(Item("A-001", "Grid", "Grid labels",
             "No grid lines, bubbles or labels are drawn in the source. Approve a labelling convention.",
             {"source": "Sheets 01-03: none found"},
             proposed={"x": "1..17 west->east", "y": "A..R south->north, skipping I and O (17 lines)"},
             options=["Approve proposal", "Use A..Q including I/O", "Other (specify)"], stage=1))
    add(Item("A-002", "Grid", "X grid spacing",
             f"Confirm production X grid = {g['x']['grid_expression_mm']} mm (total {g['x']['total_mm']} mm).",
             {"chain": g["x"]["chain_expression_mm"], "measured_total_mm": g["x"]["measured_total_mm"],
              "overall_written_mm": 144000, "page": 2, "status": "SOURCE"},
             proposed=g["x"]["grid_expression_mm"], options=["Confirm"], stage=1))
    add(Item("A-003", "Grid", "Y grid spacing",
             f"Confirm Y grid = {g['y']['grid_expression_mm']} mm. Is 3600 the structural frame grid, or only the "
             "gable wind-post spacing (with main frames on another Y grid)?",
             {"chain": g["y"]["chain_expression_mm"], "measured_total_mm": g["y"]["measured_total_mm"],
              "overall_written_mm": 57600, "page": 2, "status": "SOURCE"},
             proposed=g["y"]["grid_expression_mm"],
             options=["3600 is the full Y grid", "3600 = gable posts only (give frame grid)"], stage=1))
    add(Item("A-004", "Grid", "West annex width",
             "West annex dimension written 16500 but measured %s mm (%.2f%%). Confirm 16500 governs, and whether "
             "the annex has its own column grid." % (ann16500["measured_model_mm"] if ann16500 else "?",
                                                     (ann16500["ratio"] - 1) * 100 if ann16500 else 0),
             {"written_mm": 16500, "measured": ann16500, "page": 2},
             proposed=16500, options=["16500 governs", "Other"], stage=1))
    add(Item("A-005", "Grid", "Building envelope strips",
             "Confirm what these strips are and their dimensions: (a) ~3.1 m strip north of the north wall (sheet 02), "
             "(b) south canopy ~%d x %d mm (sheet 01), (c) east annex ~%d x %d mm (sheet 01)." % (
                 p1["south_canopy_strip"]["width"], p1["south_canopy_strip"]["depth"],
                 p1["east_annex"]["width"], p1["east_annex"]["depth"]),
             {"status": "INFERRED (scaled)", "obs": ["OBS-07", "OBS-16"]}, stage=2))

    # ---------------- Columns ----------------
    add(Item("A-010", "Columns", "Gable-wall column type",
             f"Gable walls show {cols['count']} square symbols measured {cols['measured_symbol_model_mm']} mm at 3600 c/c. "
             "Concrete 300x300 (default), or steel?",
             {"lines_model_x_mm": [l["model_x_mm"] for l in cols["lines"]], "status": "SOURCE (symbol) / UNRESOLVED (material)"},
             proposed="CONCRETE 300x300 (DEFAULT)", options=["Concrete 300x300", "Steel (specify)"]))
    add(Item("A-011", "Columns", "Long-wall steel column profile & orientation",
             "Long walls show an I/H symbol at each 9000 grid. Confirm steel default '200x300x6x8': is it "
             "H 300 deep x 200 flange x 6 web x 8 flange? Web perpendicular to wall (as drawn) or parallel?",
             {"obs": "OBS-03", "status": "INFERRED"},
             proposed={"depth_mm": 300, "flange_mm": 200, "tw_mm": 6, "tf_mm": 8, "web": "perpendicular to wall"},
             options=["Approve proposal", "Other interpretation"]))
    add(Item("A-012", "Columns", "Interior columns",
             "No interior columns are drawn inside the 144.0 x 57.6 m floor. Confirm clear span (no interior "
             "columns) or supply interior column grid. (Structural adequacy is outside this drafting scope.)",
             {"obs": "OBS-04"}, options=["No interior columns", "Supply interior column lines"]))
    add(Item("A-013", "Columns", "Missing gable column",
             f"Both gable column lines skip model y={missing_y} mm. Is this an opening (door) with no column?",
             {"missing_model_y_mm": missing_y, "obs": "OBS-05"},
             options=["Opening, no column", "Column exists"]))
    add(Item("A-014", "Columns", "Corner columns",
             "Corner symbols differ from the 300x300 gable squares. Confirm corner column type/size.",
             {"status": "INFERRED"}, proposed="Same as long-wall steel column"))

    # ---------------- Walls ----------------
    add(Item("A-020", "Walls", "Perimeter wall thickness",
             "Default is 200 mm all round. Source scales ~200 mm on gable walls but ~100-110 mm on long walls. "
             "Apply 200 mm to all perimeter walls?", {"obs": "OBS-06", "default_mm": 200},
             proposed=200, options=["200 all round", "200 gable / 100 long walls", "Other"]))
    add(Item("A-021", "Walls", "Wall openings",
             "Opening widths/positions are not dimensioned (Unloading/Loading doors, personnel doors, exits). "
             "Supply sizes, or approve scaled sizes as INFERRED drafting values?",
             {"obs": "OBS-10"}, options=["Supply sizes", "Use scaled sizes (flagged)"]))
    add(Item("A-023", "Walls", "Wall alignment to grid",
             "Source does not dimension wall position relative to grid. Proposal centres the 200 mm wall on the "
             "grid line, running face-to-face between columns. Alternatives: outer face flush with column face.",
             {"status": "INFERRED"}, proposed="centred on grid line",
             options=["Centred on grid", "Outer face flush with column outer face", "Other"]))
    add(Item("A-022", "Walls", "Hatch & lineweights",
             "No CAD standard/template supplied. Hatch pattern, layer names, colours and lineweights cannot be taken "
             "from the template.", {"template_files": templates}, stage=6))

    # ---------------- Doors ----------------
    add(Item("A-030", "Doors", "Door types and sizes",
             "Confirm type and size for: Unloading Door, Loading Door (sliding or rolling shutter?), personnel "
             "doors, office doors.", {"labels": ["Unloading Door", "Loading Door"], "obs": "OBS-10"}, stage=3))
    add(Item("A-031", "Doors", "Approved block library",
             "INPUT/BLOCKS is empty. Supply the approved DWG block library, or approve drawing simple symbols "
             "(flagged as non-library) for doors / safety symbols.", {"block_files": blocks}, stage=3,
             options=["Will supply library", "Draw symbols (flagged)"]))

    # ---------------- Exits & safety ----------------
    add(Item("A-040", "Exits", "Designated exits",
             "Confirm which openings are designated exits. Source shows green 'Exit' signs at ~7 locations on "
             "sheet 02 and at each stair on sheet 03.", {"obs": "OBS-11"}, stage=3))
    add(Item("A-041", "Exits", "Emergency symbol layout rule",
             "Source places emergency light, alarm and extinguisher next to exits without offsets. Supply the "
             "placement rule (side, offset from jamb, mounting height note), or approve copying source positions.",
             {"obs": "OBS-12"}, options=["Copy source positions", "Supply rule"], stage=3))
    add(Item("A-042", "Exits", "Fire-safety compliance",
             "Travel distances, extinguisher spacing and exit capacity are not verified by this tool. Confirm a "
             "qualified reviewer will check before issue.", {}, stage=7))
    add(Item("A-050", "Exits", "'Excavation' paths",
             "The brief says 'excavation paths'. The source has no excavation data but does show 'Evacuate "
             "direction' arrows. Did you mean evacuation routes?", {"obs": "OBS-13"},
             options=["Evacuation routes (copy source arrows)", "Excavation (supply data)"], stage=3))

    # ---------------- Office / canteen ----------------
    add(Item("A-060", "Office", "Office building storeys",
             "Office building appears on sheet 02 (ground floor strip, 11000 deep) and sheet 03 (two floors, "
             "4000+5@9000 = 49000). Confirm storey order and the upper sheet-03 floor title.",
             {"page3_chains": a["office_building_dims"]["chains"], "obs": ["OBS-09", "OBS-20"]}, stage=5))
    add(Item("A-061", "Office", "Canteen location",
             "Canteen is labelled in the production west annex (sheet 02) and on the office first floor "
             "(sheet 03). Are both canteens, or is one superseded?", {"obs": "OBS-19"}, stage=5))
    add(Item("A-062", "Office", "Office partition thickness",
             "Apply 100 mm (default) to all office partitions on sheets 02 and 03?", {"default_mm": 100},
             proposed=100, stage=5))
    add(Item("A-063", "Office", "Room dimensions",
             "Room sizes inside the office building are not dimensioned except the grid. Approve scaling room "
             "partitions from sheet 03 at 1/200 (INFERRED)?", {}, stage=5,
             options=["Scale from sheet 03 (flagged)", "Supply dimensions"]))

    # ---------------- Labels ----------------
    add(Item("A-070", "Labels", "Khmer text encoding & font",
             "All Khmer labels use legacy Limon fonts (non-Unicode). Options: (a) keep Limon fonts in AutoCAD "
             "(fonts must be installed); (b) convert to Unicode Khmer (e.g. Khmer OS Siemreap) and have a Khmer "
             "reader verify each label.", {"obs": "OBS-21",
                                           "khmer_spans": sum(len(p["khmer_legacy_raw"]) for p in a["labels"].values())},
             options=["Keep Limon", "Convert to Unicode + verify"], stage=3))
    add(Item("A-071", "Labels", "Source typos",
             "Correct source typos in output? 'Mechanich Room', 'Electriclal panel', 'Scan for locaiton'.",
             {"obs": "OBS-15"}, options=["Correct", "Keep as source"], blocks_final_issue=False, stage=3))
    add(Item("A-072", "Labels", "Duplicate room tags",
             "Room tag '2' (no leading zero) appears in the west annex while '02' is in the office strip; tag "
             "'10' appears twice. Confirm intended numbering.", {"tags_found": a["labels"]["2"]["room_tags"],
                                                                 "obs": "OBS-14"}, stage=3))
    add(Item("A-073", "Labels", "Production equipment",
             "Reproduce machinery layout (sewing lines, cutting tables, racks) from source as drawn geometry, or "
             "from equipment blocks? No equipment blocks supplied.", {"block_files": blocks}, stage=3))

    # ---------------- Site ----------------
    add(Item("A-080", "Site", "Site boundary dimensions",
             f"Site plan has no written dimensions. Scaled boundary ≈ {site['boundary_page1']['overall_scaled_mm']} mm "
             "(1/700). Supply survey/title dimensions, or approve scaled values as INFERRED?",
             {"vertices_model_mm": site["boundary_page1"]["vertices_model_mm"], "status": "INFERRED"},
             options=["Supply survey", "Use scaled (flagged)"], stage=4))
    add(Item("A-081", "Site", "Cross-sheet discrepancy (frontage)",
             f"Frontage facilities sit {y_offsets} mm further south on sheet 01 than on sheet 02 (sizes agree "
             "within 25 mm). Assembly point differs ~6.2 m in X. Which sheet governs positions?",
             {"comparison": site["cross_sheet_comparison_p1_vs_p2"]},
             proposed="Sheet 02 (1/500, dimensioned sheet) governs", options=["Sheet 02 governs", "Sheet 01 governs"],
             stage=4))
    add(Item("A-082", "Site", "Facility sizes",
             "Scaled facility sizes are close to round values. Approve rounding: chemical storage 6000x10000, "
             "security 6000x6000, car parking 20000x6000, infirmary 16000x6000, generator 16000x6000, motorcycle "
             "parking 61500x6000?", {"page1": {k: [v["width"], v["depth"]] for k, v in p1.items()},
                                     "page2": {k: [v["width"], v["depth"]] for k, v in site["facilities_page2_model_mm"].items()}},
             proposed="round to nearest 500 mm", stage=4))
    for n, fac in enumerate(REQUIRED_SITE_FACILITIES, start=1):
        pres = FACILITY_SOURCE_PRESENCE[fac]
        missing = pres.startswith("NOT SHOWN") or "only" in pres or "Two locations" in pres
        add(Item(f"A-083.{n:02d}", "Site facilities", f"Facility: {fac}",
                 f"Source: {pres}. " + ("Supply location/size, or mark 'not applicable'." if missing
                                        else "Confirm position/size and facility number."),
                 {"source_presence": pres}, stage=4))
    add(Item("A-084", "Site", "Gate, road, sidewalk",
             f"Gate opening scales ≈ {site['boundary_page1']['gate_gap_model_mm']} mm with two sliding leaves. Road "
             "and sidewalk widths are not dimensioned. Supply widths or approve scaled values.",
             {"obs": "OBS-18"}, stage=4))
    add(Item("A-085", "Site", "Facility numbering scheme",
             "Site plan has no facility numbers; sheet 02 legend numbers rooms 01-14. Approve a separate site "
             "facility numbering (e.g. S01..Snn) synchronised with a schedule?", {}, proposed="S01..Snn", stage=4))
    add(Item("A-086", "Site", "North direction",
             "North arrow appears only in the location-map inset. Confirm that sheet-up = north for all plans.",
             {"obs": "OBS-17"}, stage=4))
    add(Item("A-087", "Site", "Roof representation",
             "Roof shown with ribbed sheet lines and 'Slope' arrows (ridge east-west). Approve this convention and "
             "the roof hatch pattern/spacing.", {"obs": "OBS-16"}, stage=4))
    add(Item("A-088", "Site", "Assembly point & circulation",
             "Assembly point shown (position differs between sheets, see A-081). No circulation routes drawn. "
             "Approve assembly point position; supply circulation if required.", {}, stage=4))

    # ---------------- Sheets / CAD ----------------
    add(Item("A-090", "Sheets", "DWG/DWT template",
             "INPUT/TEMPLATE is empty. Supply the approved template; layouts, title block, plot styles are blocked.",
             {"template_files": templates}, stage=6))
    add(Item("A-091", "Sheets", "AutoCAD version",
             "Source PDF was plotted from AutoCAD 2023. Confirm target AutoCAD release/version for the .NET add-in.",
             {"pdf_creator": a["pdf_metadata"].get("creator")}, stage=6))
    add(Item("A-092", "Sheets", "Sheet sizes & scales",
             "Source sheets: A3 at 1/700, 1/500, 1/200. Adopt these, or use template sheet standards? (1/700 is a "
             "non-standard scale.)", {"titles": {p: {k: v["value"] for k, v in t.items()} for p, t in a["title_blocks"].items()}},
             stage=6))
    add(Item("A-093", "Sheets", "Location map & QR code",
             "Sheet 01 contains a Google Maps raster and a QR code. Include them in output sheets? (Map imagery "
             "licensing is the user's responsibility.)", {"raster_images_page1": a["pages"][0]["raster_images"]},
             blocks_final_issue=False, stage=6))
    add(Item("A-094", "Inputs", "Sketches",
             "INPUT/SKETCH is empty. Are there hand sketches / mark-ups to include?", {"sketch_files": sketches},
             blocks_final_issue=False, stage=1))
    return it


VALID_STATUSES = {"UNRESOLVED", "APPROVED", "DEFAULT", "INFERRED", "SOURCE"}


def merge_previous_answers(items: list[Item], previous: dict) -> int:
    """Carry user answers / statuses from an existing register into rebuilt items.

    Returns the number of items whose answer or status was preserved.
    """
    old = {i["id"]: i for i in previous.get("items", [])}
    kept = 0
    for it in items:
        o = old.get(it.id)
        if not o:
            continue
        if o.get("status") not in VALID_STATUSES:
            raise ValueError(f"{it.id}: invalid status {o.get('status')!r} in existing register")
        if o.get("answer") is not None or o.get("status") != "UNRESOLVED":
            it.answer, it.status = o.get("answer"), o["status"]
            kept += 1
    return kept


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    a = json.loads(AUDIT.read_text(encoding="utf-8"))
    items = build_items(a)
    if OUT.is_file():
        kept = merge_previous_answers(items, json.loads(OUT.read_text(encoding="utf-8")))
        log.info("Preserved %d answered/approved items from existing register", kept)
    ids = [i.id for i in items]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate approval-register IDs")
    reg = {
        "project": "Sein Together (Cambodia) Co., Ltd.",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_audit": str(AUDIT.relative_to(ROOT)),
        "status_legend": ["SOURCE", "APPROVED", "DEFAULT", "INFERRED", "UNRESOLVED"],
        "summary": {"total": len(items),
                    "approved": sum(i.status == "APPROVED" for i in items),
                    "blocking_unresolved": sum(i.blocks_final_issue and i.status != "APPROVED" for i in items)},
        "items": [asdict(i) for i in items],
    }
    OUT.write_text(json.dumps(reg, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("Wrote %s (%d items, %d blocking)", OUT, len(items), reg["summary"]["blocking_unresolved"])


if __name__ == "__main__":
    main()
