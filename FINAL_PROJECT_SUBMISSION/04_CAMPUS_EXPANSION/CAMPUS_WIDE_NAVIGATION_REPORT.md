# Phase 17 — Unified Campus-Wide Navigation & Explorer Report

## 1. Unified Multi-Page Graph Coverage

All primary navigation and visualization modules now run directly against `load_expanded_campus_map()` (`88` locations across `11` buildings + `21` outdoor facilities and `130` pathways) via the existing `RouteFinder` (`Dijkstra` shortest distance / fastest time and `BFS` minimum transitions) and `AccessibilityEngine`:

- **`pages/navigation.py` (Find Accessible Route):** Supports outdoor-to-outdoor (`Main Gate -> Dining -> Hostels -> Sports Playground`), outdoor-to-indoor (`Main Gate -> FET 4F HPC Lab`), and indoor-to-outdoor (`FET 4F HPC Lab -> Sports Playground`) route planning, plus cross-page deep linking (`nav_prefill_dest`) from Building Explorer.
- **`pages/building_explorer.py` (New Directory Page):** Displays filterable Tier 1/2/3 Building Cards for all 11 structures, live multi-filter table (`88` facilities by query, 10 map layers, floor, wheelchair accessibility), indoor-vs-exterior navigation clarity badges, and 1-click **2D Map**, **3D Twin**, and **Route** handoff buttons.
- **`pages/campus_map.py` & `pages/3d_campus_map.py`:** Synchronize inspected target IDs (`st.session_state["selected_campus_target"]`) bidirectionally so inspecting a Hostel, Dining Hall, or FET Lab in 2D carries straight into the 3D scene and vice-versa.
- **`pages/dashboard.py` & `pages/accessibility.py` & `pages/obstacle_reports.py`:** Updated analytics KPIs and obstacle graph registration to surface campus-wide infrastructure coverage alongside FET indoor telemetry.

## 2. Wheelchair Accessibility Safeguards

During Phase 17 graph integration and testing, routing from `FET_4F_HPC_CLUSTER` -> `OUT_SPORTS_PLAZA` initially revealed that an outdoor connector touching `OUT_FET_FRONT_PORTICO` (the monumental front steps) could permit wheelchairs along the bottom portico edge even though step entry into FET was disabled. Replacing `CONN_EXP_04` with `OUT_SPORTS_PLAZA <-> OUT_QUAD_CENTRAL` (`74m`, `wheelchair_accessible=True`) ensures all wheelchair journeys cleanly traverse the flat Quadrangle Promenade and `OUT_FET_WEST_RAMP` (`wheelchair_connected_components = 1`) without touching monumental stair portals.
