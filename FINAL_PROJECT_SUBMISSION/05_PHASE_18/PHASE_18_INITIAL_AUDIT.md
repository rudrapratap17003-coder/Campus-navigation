# Phase 18 — Initial Repository, 3D Model & Navigation Baseline Audit

- **Audit Date:** 2026-11-29
- **Git Branch & Commit Baseline:** `main` · `2a50ca1` (*"Expand campus-wide 2D and 3D digital twin"*)
- **Automated Baseline Verification:** `232` tests executed via `.venv\Scripts\python.exe -m unittest discover -s tests -v` in `95.698s` -> **`OK` (`0` failures, `0` skips)**; `python -m modules.health` -> **`HEALTHY`** (`total_latency_ms = 23.21`, `jain_digital_twin = 79 / 106`, `expanded_campus = 88 / 130`, `benchmark_model = 15 / 17`, `issues = []`).

---

## 1. Repository & Asset Inventory

| Asset / Module Group | Observed Contents | Current Status |
|---|---|---|
| Aerial Imagery (`assets/floor_plans/Screenshot *.png`) | `4` satellite captures (`132059.png`, `132358.png`, `132418.png`, `132429.png`) | Covers FET octagon, NH-948, Pipe Line Rd, `Sbmjce Dinning Hall`, Twin Courtyard Hostels, Sports Playground Plaza, North Clay Courts, Cricket Oval, Aquatics Pool, Colosseum, East Academic Cluster, North Villas, West Substation, South Parkland & Pond. |
| Evacuation Plans (`assets/floor_plans/WhatsApp *.jpeg`) | `5` FET floor plans (`0F..4F`) | Shows annular yellow corridors, central octagonal amphitheater courtyard, 4 cardinal stairwells, elevator lobby alcoves, room doorway wall gaps, and double fire-exit portals. |
| Campus Spatial JSONs (`data/jain_global_campus.json`, `data/campus/*.json`) | `79` core nodes / `106` edges + `8` modular files -> `88` expanded nodes, `130` paths, `11` buildings, `7` roads | Verified graph connectivity (`is_valid = True`, `1` component, `1` wheelchair component). |
| 3D Scene Engine (`modules/jain_digital_twin.py`, `3639` lines) | Three.js `r128` WebGL viewer + `OrbitControls` | Models all 11 building footprints + 5-floor FET + route spline + 130 instanced trees. |
| 2D Cartography (`modules/indoor_map.py`, `pages/campus_map.py`) | North-UP Plotly map with 10 layer filters & Building Focus | Synchronizes `selected_campus_target` across Explorer, 2D Map, and 3D Twin. |

---

## 2. Current 3D Model Audit Across All 11 Buildings

| Building ID | Current Implementation (`modules/jain_digital_twin.py`) | Architectural Gaps Identified for Phase 18 | Verification / Reference Availability |
|---|---|---|---|
| `BLD_FET` (Flagship, `Tier 1`) | 5 octagonal slabs, corridor ring fill, translucent curtain walls, mullions, staircases w/ rails, glass elevator shaft, portico canopy & west ramp, node boxes w/ corner posts & minimal furniture | Missing **architectural doors** (frames, leaves, handles, hinges, double main entrance/fire exit doors), discrete **window frames/divided mullions/sills** around facades, room wall-doorway partitions, `"FACULTY OF ENGINEERING & TECHNOLOGY"` fascia sign, ceiling light strips, elevator metallic doors, and ground lobby desks. | `IMAGE_DERIVED` (5 FET plans + `132059.png`); facade mullion intervals `APPROXIMATE`. |
| `BLD_DINING` (`OUT_DINING_COMPLEX`, Canteen, `Tier 2`) | Simple `dBase` box (`34x8.2x20`), glowing glass band, orange roof box (`terrace`) | **Major Phase 18 Target:** Lacks main entrance archway, double doors & window frames, `"CANTEEN"` exterior signage, explicit accessible entrance ramp (`OUT_DINING_COMPLEX` plaza + handrails/landing), removable cutaway roof, and **any interior** (no floor tiles, dining tables, individual chairs, circulation aisles, wheelchair turning zones, serving counter, prep area, menu placeholder, bins, or interior lighting). | Exterior footprint `IMAGE_DERIVED` (`132418.png`). **Interior plan, table layout, menu, and ramp slope are `UNVERIFIED` / `APPROXIMATE SCHEMATIC`**. |
| `BLD_HOSTELS` (`Tier 2`) | Twin U/E 4F blocks w/ courtyard turf & glow bands | Needs multi-bay window frames, entrance doors/portals, `"STUDENT HOSTELS"` signboard, perimeter benches/shrubs. | Exterior massing `IMAGE_DERIVED` (`132418.png`). Wing gender & interiors `UNVERIFIED`. |
| `BLD_ADMIN` (`Tier 2`) | Concrete block + pediment + 4 cylindrical pillars | Needs front double glass entrance doors, framed window bays, entrance steps/side curb ramp, `"ADMINISTRATION"` signage. | `IMAGE_DERIVED` (`132358.png`) / `APPROXIMATE`. |
| `BLD_COLOSSEUM` (`Tier 2`) | Elliptical bowl + 16 pillars + dome cap | Needs arched entrance glazing/doors, fascia sign `"THE COLOSSEUM"`, front approach apron lighting. | `IMAGE_DERIVED` (`132358.png`) / `APPROXIMATE`. |
| `BLD_CRICKET` (`Tier 2`) | Track, turf, pitch, rope, small stand | Needs sightscreen boards, boundary flags, expanded dugout/stand benches, floodlight masts, perimeter fencing/railings. | `IMAGE_DERIVED` (`132358.png`) / `APPROXIMATE`. |
| `BLD_AQUATICS` (`Tier 2`) | Concrete deck, water, lane stripes, starting blocks, west glass canopy | Needs deck railings, entrance portal, diving/lap deck framing, `"AQUATICS"` sign. | `IMAGE_DERIVED` (`132358.png`) / `APPROXIMATE`. |
| `BLD_EAST_ACADEMIC` (`Tier 3`) | Two-wing blocks + glass bridge | Needs facade window rows, entrance portal doors, signage. | `IMAGE_DERIVED` (`132358.png`, `132429.png`) / `APPROXIMATE`. |
| `BLD_AEROSPACE` (`Tier 3`) | Barrel-vaulted cylinder + tarmac | Needs industrial rolling hangar doors, clerestory strip glazing, `"AEROSPACE LABS"` sign. | `APPROXIMATE`. |
| `BLD_HOSTEL_NORTH` (`Tier 3`) | Three orange-roofed blocks | Needs facade window strips, entrance frames, perimeter path link curb. | `IMAGE_DERIVED` (`132358.png`) / `APPROXIMATE`. |
| `BLD_WEST_SUBSTATION` (`Tier 3`) | Concrete pad + transformer box | Needs chain-link perimeter fence bays, warning/utility doors, transformer cooling fins. | `IMAGE_DERIVED` (`132059.png`, `132418.png`). |

---

## 3. Existing Accessibility, Navigation & Environment Limitations

1. **Canteen Entrance & Accessibility Provenance:** In the baseline graph, `OUT_DINING_COMPLEX` connects via outdoor paved paths (`25–88m`) to Quadrangle, Hostels, Sports Plaza, Colosseum, and East Academic, but **no physical ramp gradient, doorway clear width, or interior wheelchair turning audit exists in any source document**. Phase 18 models an approachable entrance ramp (`1:14` schematic ramp + handrails + level landing) AND an internal circulation layout (`1.8m` aisles + `1.5m` wheel turning zones) **while explicitly flagging Canteen physical accessibility compliance as `UNVERIFIED — Schematic Representation Awaiting Physical Measurement`**.
2. **Environmental Realism:** Roads and walkways can be visually separated further (curb margins, crosswalks, distinct paving stone strips, streetlights, directional signposts, campus parking stall stripes, park benches, shrub hedges, multi-species instanced trees placed strictly outside road/court/ramp footprints).
3. **2D↔3D Synchronization & Performance:** `pages/campus_map.py`, `pages/building_explorer.py`, `pages/navigation.py`, and `pages/3d_campus_map.py` sync `selected_campus_target`; Phase 18 strengthens direct Building↔Entrance↔Camera sync (including `Canteen Interior`, `Canteen Entrance`, `Dining Area`, `Food Counter`, and Morning/Afternoon/Evening lighting presets) while keeping repeated doors, windows, chairs, trees, and lampposts batched via `InstancedMesh` / shared geometries and capped WebGL cleanup.
