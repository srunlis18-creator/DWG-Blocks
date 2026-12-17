# Lessons already paid for

- **accoreconsole from Git-Bash** hangs: MSYS rewrites `/i` `/s`. Call from Python subprocess (list args, stdin=DEVNULL), CRLF script ending `_.QUIT _Y`, or `MSYS_NO_PATHCONV=1`. Set `ACCORE_EXE` if AutoCAD is not 2023.
- **ezdxf cannot write DWG** and cannot read DWG: convert with AutoCAD (`dwg_convert.py`, DXFOUT into `OUTPUT/WORK/dwg2dxf/`).
- **Block definitions differ per DWG** (C1 300 in library, 200 in HK Meitai): measure the hatch, never the bbox.
- **Far-base blocks:** `insert = target - R(rot) * S * geom_centre`.
- **Evacuation segment ends** must lie exactly on the exit point (wall centre line).
- **Combining sheets:** never copy `*handle` layout attributes (viewport_handle -> ePermanentlyErased crash on CTAB). Floors +200 m (or 1 km when a park trace exists) apart.
- **Library layout '1'** was never activated: viewports id 0 / status 0 plot empty. Give overall id 1 and main id 2, status 2.
- **Open DWG blocks the save:** close it in AutoCAD first (never answer with an _R01 copy).
- **ezdxf previews:** ACI 7/ByBlock render white -> `ColorPolicy.COLOR_SWAP_BW`; `draw_layout` hides layer-colour-7 entities. Check the AutoCAD output, not the ezdxf preview.
- **DIMFXLON=1** extension lines render huge in ezdxf: `dimfxlon=0`, `dimexo = gap/S - fxl`.
- **MEASUREMENT=0** drawings need the imperial ANSI31 definition.
- **Rounding hatch keys** to a grid splits walls into dashes: cluster first.
- **`fitz.Rect.intersects()`** is False for pure horizontal/vertical lines: use an explicit bounds test.
- **Raster PDF text layer** digits are split ("4002000" = 400 + 2000): use it only to locate chains.
- **Big DXFs** (Kniteracy 115 MB, ~10 min load): run probes in the background, load once.
- **Style master** has 40k+ entities: never scan model space in COM loops.
- **Viewport extents:** keep within 62.4 m of height for 1:300 on the 208 mm viewport; 388 mm width fits ~110 m at 1:300.
- **Limon fonts** are cp1252 glyph codes, not Unicode: keep exactly, never re-encode; verify by rendering the TTF.
