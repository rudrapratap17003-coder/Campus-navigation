# Phase 17 — Campus Spatial Data Architecture (`data/campus/`)

## 1. Architectural Strategy: Zero-Regression Layered Expansion

The Phase 17 spatial data suite expands the single-building-focused application into a **88-location, 130-pathway, 11-building JAIN Global Campus digital twin** while keeping the baseline graph (`data/jain_global_campus.json`, `79` locations and `106` connections) and its loader (`load_jain_campus_map()`) completely intact. This separation guarantees zero regressions across legacy unit tests and health probes while enabling full-campus 2D/3D cartography and routing through `modules/campus_expansion.py` (`load_expanded_campus_map()`).

## 2. Modular Dataset Schema (`data/campus/*.json`)

| File | Primary Contents | Record Counts |
|---|---|---|
| `campus_config.json` | Schema metadata, 2D/3D coordinate rules, 10 interactive map layers, 11 3D camera presets, tier definitions, honest data limitations | `10` map layers, `11` cameras, `3` tiers |
| `campus_boundaries.json` | Outer campus boundary (`x: [-82..164], y: [-155..146]`) and color-coded district zone polygons | `1` outer boundary, `7` zones |
| `campus_buildings.json` | Complete building inventory across Tier 1 (FET 5F indoor), Tier 2 (aerial complexes), and Tier 3 (east cluster, villas, hangar, substation) | `11` buildings |
| `campus_facilities.json` | 9 Phase 17 aerial-derived outdoor nodes (`OUT_SPORTS_PLAZA`, `OUT_NORTH_COURTS`, `OUT_CENTRAL_LAWN`, `OUT_GARDEN_PARK`, `OUT_CAMPUS_POND`, `OUT_FET_WEST_PARKING`, `OUT_WEST_SUBSTATION`, `OUT_EAST_ACADEMIC`, `OUT_HOSTEL_NORTH_CLUSTER`) + base layer tags | `9` new nodes + `12` layer maps |
| `campus_pathways.json` | Vehicular roadways (`roads`) and 24 accessible outdoor walkways (`CONN_EXP_01..24`) joining all new nodes seamlessly | `7` roadways, `24` new pathways |
| `campus_entrances.json` | Verified gate and building entrance portals with accessibility and door type metadata | `8` entrances |
| `campus_accessibility.json` | Curb ramps, 5-floor elevator stack, accessible parking bays, accessible restrooms, and stepped barrier documentation | `10` features, `2` barriers |
| `campus_landmarks.json` | Prominent campus plazas/landmarks and water polygons (`WF_POND`, `WF_POOL_BASIN`) | `6` landmarks, `2` water bodies |

## 3. Shared Unified Coordinate Reference System

Every 2D node, building footprint, zone polygon, road polyline, and 3D Three.js object uses one unified schematic campus metric coordinate frame:
- **Origin `(0.0, 0.0)`:** Center of the FET Main Engineering Complex (`BLD_FET`) octagonal amphitheater courtyard.
- **2D Orientation (`floor_filter = -1`):** `+X` = East, `-X` = West, `-Y` = North (`Swimming Pool`, `Cricket Oval`, `North Hostels`), `+Y` = South (`NH-948 Highway`, `Main Gate`, `South Parkland`). Plotly renders `y_range = [165.0, -162.0]` so **North points strictly UP**.
- **3D Transform (`location_to_3d_coords`):**
  - `X_3D = X_2D`
  - `Z_3D = Y_2D` (`-Z` North, `+Z` South)
  - `Y_3D (elevation) = 0.0` for outdoor nodes (`floor = -1`), and `0.5 + floor * 6.0` for FET indoor levels (`Floor 0 = 0.5m` up to `Floor 4 = 24.5m`).

## 4. Python Integration API (`modules/campus_expansion.py`)

- `load_expanded_campus_map()` — Merges baseline `79` nodes / `106` edges with `9` additional nodes / `24` edges into a validated `CampusMap` (`88` locations, `130` pathways) and attaches full building, road, zone, and water metadata under `_raw_data["expansion"]`.
- `get_campus_buildings()` — Returns ordered Tier 1 -> Tier 2 -> Tier 3 building descriptors.
- `get_building_details()` / `get_nearby_facilities()` — Powers synchronized 2D, 3D, and Building Explorer inspector drawers.
- `filter_locations_by_layers()` — Implements the 10-layer visibility model cleanly.
- `validate_coordinate_consistency()` — Enforces graph connectivity (`is_valid=True`, `connected_components=1`, `wheelchair_connected_components=1`) and millimeter 2D-to-3D transform parity (`0` transform errors).
