# Phase 18 Campus & Indoor/Outdoor Navigation Validation Report

**Graph Model:** `load_expanded_campus_map()` (`88` locations, `130` pathways across `11` buildings + `79/106` preserved FET+core graph)  
**Engines Tested:** `RouteFinder` (Dijkstra & BFS), `AccessibilityEngine`, `ObstacleManager`, and ID-based Two-Way Sync Helpers

---

## 1. Required 10+ Campus Journeys (Dijkstra vs. BFS, Wheelchair Mode)

All journeys verified directly on the live expanded campus graph with zero staircase traversals:

| # | Origin ➔ Destination | Dijkstra Dist | Steps | BFS Dist | BFS Steps | Exact Verified Dijkstra Step-Free Route Path |
| :-: | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | Main Gate ➔ FET | 143.0 m | 3 | 150.0 m | 3 | `OUT_GATE_MAIN -> OUT_GARDEN_PARK -> OUT_FET_WEST_RAMP -> FET_G_ENTRANCE_FOYER` |
| 2 | Main Gate ➔ Hostels | 190.0 m | 3 | 190.0 m | 3 | `OUT_GATE_MAIN -> OUT_QUAD_CENTRAL -> OUT_DINING_COMPLEX -> OUT_HOSTEL_BLOCKS` |
| 3 | Main Gate ➔ Canteen | 135.0 m | 2 | 135.0 m | 2 | `OUT_GATE_MAIN -> OUT_QUAD_CENTRAL -> OUT_DINING_COMPLEX` |
| 4 | FET ➔ Canteen | 105.0 m | 3 | 105.0 m | 3 | `FET_G_ENTRANCE_FOYER -> OUT_FET_WEST_RAMP -> OUT_QUAD_CENTRAL -> OUT_DINING_COMPLEX` |
| 5 | FET ➔ Playground | 130.0 m | 4 | 134.0 m | 3 | `FET_G_ENTRANCE_FOYER -> OUT_FET_WEST_RAMP -> OUT_QUAD_CENTRAL -> OUT_DINING_COMPLEX -> OUT_SPORTS_PLAZA` |
| 6 | FET ➔ Parking | 115.0 m | 3 | 115.0 m | 3 | `FET_G_ENTRANCE_FOYER -> OUT_FET_WEST_RAMP -> OUT_QUAD_CENTRAL -> OUT_PARKING_ACC` |
| 7 | Hostels ➔ Canteen | 55.0 m | 1 | 55.0 m | 1 | `OUT_HOSTEL_BLOCKS -> OUT_DINING_COMPLEX` |
| 8 | Hostels ➔ Playground | 42.0 m | 1 | 42.0 m | 1 | `OUT_HOSTEL_BLOCKS -> OUT_SPORTS_PLAZA` |
| 9 | Parking ➔ FET | 115.0 m | 3 | 115.0 m | 3 | `OUT_PARKING_ACC -> OUT_QUAD_CENTRAL -> OUT_FET_WEST_RAMP -> FET_G_ENTRANCE_FOYER` |
| 10 | Canteen ➔ Main Gate | 135.0 m | 2 | 135.0 m | 2 | `OUT_DINING_COMPLEX -> OUT_QUAD_CENTRAL -> OUT_GATE_MAIN` |
| + | Main Gate ➔ FET 4F HPC | 195.0 m | 9 | 202.0 m | 9 | `OUT_GATE_MAIN -> OUT_GARDEN_PARK -> OUT_FET_WEST_RAMP -> FET_0F_ELEVATOR -> 1F -> 2F -> 3F -> 4F -> FET_4F_STAIRS_WEST (concourse hub) -> FET_4F_HPC_CLUSTER` |

> **Wheelchair Verification:** `OUT_GATE_MAIN -> FET_4F_HPC_CLUSTER` routes strictly via `OUT_FET_WEST_RAMP` + `FET_0F..4F_ELEVATOR` (`has_elevator=True`, `has_stairs=False` on all steps). Note `FET_4F_STAIRS_WEST` acts as a flat horizontal corridor node (`from_floor=4 -> to_floor=4`, `has_stairs=False`).

---

## 2. Dynamic Obstacle Detour & ID-Based 2D ↔ 3D Synchronization

- **Obstacle Recalculation:** Submitting & verifying a `Construction work` obstruction across `OUT_QUAD_CENTRAL <-> OUT_DINING_COMPLEX` removes that direct corridor from routing and automatically detours via accessible perimeter connectors (`test_dynamic_obstacle_detour_around_canteen`).
- **Two-Way ID Synchronization:** Implemented pure canonical mapping `resolve_sync_target_ids()` and pre-widget Streamlit state syncing (`_map2d_last_synced_target`, `_map3d_last_synced_target`, `shared_route_spec`) across [`pages/building_explorer.py`](../../../pages/building_explorer.py), [`pages/navigation.py`](../../../pages/navigation.py), [`pages/campus_map.py`](../../../pages/campus_map.py), and [`pages/3d_campus_map.py`](../../../pages/3d_campus_map.py).
- **Live Browser Sync Evidence:** Clicking `2D Map` on `SBMJCE Dining Complex & Cafeteria` in Building Explorer synced `[Outdoor] SBMJCE Dining Complex & Cafeteria (OUT_DINING_COMPLEX)` cleanly in 2D (`19_synced_2d_selected_building.png`), and clicking `Open in 3D Campus Digital Twin` framed & opened `BLD_DINING` in the 3D Inspector (`20_synced_3d_selected_building.png`).
