---
name: site-plan-generator
description: >
  Generate the overall site plan with boundary, gate, road, sidewalk, building, facilities, numbering, and legend.
---

# Site Plan Generator

## Newest rules (28-12-2026) - these win
Read `KNOWLEDGE/LIS_STANDING_RULES.md` first. Land boundary needs no exact length. From another company's PDF take only land, roads and buildings, never its name or QR code. Sharp map from a better source, modest size, site drawn on it as ទីតាំងស្នើសុំ.

Draw boundary, main gate, sidewalk, road, and production building using approved coordinates. Represent the zinc/metal-sheet roof using the approved roof hatch/line convention. Place and number security post, motorcycle parking, car parking, garden, warehouse, waste storage, canteen, accommodation, generator, air compressor, boiler, chemical stock, infirmary, breastfeeding room, wastewater treatment plant, and toilets. Include other items only when supplied or approved. Generate a numbered schedule from the same facility data used for number tags so they cannot diverge. Never guess facility positions.

## Land boundary from a park master plan (learned 2026-12-15, KH_FACTORY_0821)
- Look in INPUT/PDF for the park master plan (平面规划图). The user says one of its buildings is ours. Pick it by:
  - the address building letter (e.g. អគារលេខ I = I栋);
  - its floor count and area;
  - shape. The building outline must fit our model outline within about 0.2 m. KH_FACTORY_0821: I栋 2F 5622.74 m2, fit residual 0.12 m.
- Fit a similarity (scale + rotation + shift) from the 4 building corners, then transform these plot lines into model coordinates:
  - the tree-row road edge;
  - the dividing lines to the neighbouring plots.
- Road width comes from the plan's dimension, e.g. 13.00 m from the road edge to the plot line.
- North comes from the survey coordinate labels (X/Y in km, UTM 48N). They beat the compass rose, which was 6.7 deg off.
- Guard room and gate keep their client sizes. Move them with the corner they belong to and mark them INFERRED.
- Verify by drawing our boundary back onto the master plan render (inverse transform). The lines must coincide.
- Sheet 01 is a layout of the project's single DWG (see layout-and-plot-manager).
- Trace the whole master plan into the site model (`ENGINE/client_redraw/context.py`, site.json `master_plan`):
  - Every stroked path, de-duplicated, with label leaders and glyph strokes dropped.
  - Transform with the building fit and draw grey (ACI 8), lineweight 0, on SITE-CONTEXT. Skip lines inside our own plot.
  - Sheet 01 right column (top to bottom): location map 80 mm wide with the QR beside it, then the park key plan viewport 122 x 78 mm at 1:4000-10000, then the legend.
  - Key plan: our plot red-filled and labelled ទីតាំងរោងចក្រ / Our factory, other buildings labelled "Building A..".
  - Put the key-plan marks on SITE-KEYPLAN, frozen in the main viewport.
  - Floors are combined 1 km apart in model space so they stay clear of the park.
- User 2026-12-15: the park key-plan box was rejected (red X).
  - Keep `master_plan.key_plan.enabled: false`.
  - The park trace stays only as grey context around our plot.
- Main viewport scale: `sheet.scale: "auto"` picks the largest scale from `sheet.scales` whose plot, plus a tight margin and the road, fills the 251.5 x 234.5 mm viewport. KH_FACTORY_0821 gives 1:350.
- CORRECTION (user 2026-12-15, screenshot): when a park master plan exists, the main viewport must show the WHOLE park, not just our plot.
  - Set `sheet.fit: "park"`.
  - View scale VS = smallest standard scale that fits the traced park. KH_FACTORY_0821 gives 1:2500.
  - The viewport is display-locked and the title block shows VS.
  - Our plot (boundary, hatch, tags, dims) keeps its detail annotation scale S (1:350), so it reads exactly as the plot drawing zoomed out.
- Template site conventions (HK Meitai site plan, user 2026-12-15 "check the template"):
  - Roads: the road's two edge lines end in an open arrow head pointing where the road goes, with a "towards ..." label past the tip (ឆ្ពោះទៅ... `eq<aHeTA...`) and the road name inside the band. Code: `site.json road_arrows`, `SiteBuilder.road_arrows()`, text at the view scale (1.5 x VS).
  - Land boundary: red double line (land line + inner face), lineweight 0.30, Continuous, no fill (`boundary.line_style`). Draw the grey park context first so the red line sits on top, and drop master-plan lines that run along our boundary.
  - Garden: `garden` polygon on SITE-GARDEN, GRASS hatch in green. Trees use the library block `uuk` centred on each point (its geometry is far from the base point), canopy about 4 m, in rows inside the fence and in open strips. Positions are INFERRED until the user approves.
- Limon (legacy Khmer) spelling: render candidates with C:/Windows/Fonts/LMNR1.TTF in PIL and compare before writing new Khmer text. Verified: សួនច្បារ `sYnc,ar`, ឆ្ពោះទៅច្រកចូល `eq<aHeTARckcUl`, ផ្លូវក្នុងសួន `pøÚvkñúgsYn`, ផ្លូវសាធារណៈ `pøÚvsaFarN³`, ឈើ `eQI`.

## Site flow from FACTORY TEMPLATE.dwg (2026-12-21)
Follow Flow B in `KNOWLEDGE/FACTORY_TEMPLATE.md`: Google-map boundary (measure segments) → read roofs/trees/entrance → road to the national road with arrow heads + ឆ្ពោះទៅ… label → sidewalk trimmed at the gate → buildings 01, 02 … per sketch → blue PLASTI roof hatch → boiler/generator/compressor/waste/dormitory/parking/garden/trees (Blocks.dwg `Boiler A/B`, `Air Compressor A/B`, `Main Gate A/B/C`) → numbered circles → schedule សម្គាល់ (LANG LANG order: security post, generator, dormitory, canteen, moto parking, domestic waste, car parking, hazardous, non-hazardous, main electrical, air compressor, firewood, EDC; assembly area unnumbered) → location crop ប្លង់បង្ហាញទីតាំង with ទីតាំងស្នើសុំ red box, north "N", QR "Scan for location".

## New factory from the template flows
Use `ENGINE/new_factory/build.py` with a project model (see KNOWLEDGE/FACTORY_TEMPLATE.md, "Drawing a new factory with these flows"). Use every Blocks.dwg block the project needs, choose door types by area use, mark assumptions INFERRED, deliver DWG only until the user confirms.

## User corrections 21-12-2026 (SAIER)
Copy W1, the 1-xxx dimstyle and the emergency symbols exactly from FACTORY TEMPLATE.dwg (layer 0, no colour/thickness, template scales) and compare the plot with the template before reporting. Dimensions black and thin; area text 1.5-2 x scale; English company name then Khmer; address in Khmer; Latin letters in Limon text in an English font; site plan north up with map + QR top right. Details: KNOWLEDGE/HOUSE_STYLE_AND_RULES.md.

## Lis's drafting flows
Follow KNOWLEDGE/LIS_DRAFTING_FLOWS.md step by step (Instruction.pdf 22-12-2026). Key: no evacuation route along the boundary wall (arrows only); one yellow rectangle + Khmer/English tag per production line; one note per area; number small offices 01, 02 with a note outside the view.
