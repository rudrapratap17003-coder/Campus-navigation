# Phase 18 Accessibility Validation & Honest Disclosure Report

**Project:** Accessible Campus Navigator  
**Scope:** [`data/campus/campus_accessibility.json`](../../../data/campus/campus_accessibility.json), [`data/campus/campus_entrances.json`](../../../data/campus/campus_entrances.json), [`data/campus/campus_buildings.json`](../../../data/campus/campus_buildings.json), [`modules/accessibility.py`](../../../modules/accessibility.py), [`modules/jain_digital_twin.py`](../../../modules/jain_digital_twin.py)

---

## 1. Wheelchair Routing & Step-Free Barrier Guarantees

- **FET Multi-Floor Elevation:** Step-free routes into FET bypass the front grand steps (`OUT_FET_FRONT_PORTICO`, flagged in `stepped_barriers`) via the West `1:14` Access Ramp (`OUT_FET_WEST_RAMP`) and use `FET_*F_ELEVATOR` across levels `0F–4F`. Zero staircase segments (`has_stairs == True`) are permitted when `wheelchair_accessible=True`.
- **Stepped Barriers Registered:** Both `OUT_FET_FRONT_PORTICO` and `FET_0F_STAIRS_SOUTH` are enforced by backend routing and surfaced visually on 2D and 3D layers.
- **Dynamic Obstacle Synchronization:** Blocking `OUT_QUAD_CENTRAL <-> OUT_DINING_COMPLEX` (via verified `ObstacleManager` report) immediately forces route recalculation around the Canteen quadrangle via secondary accessible connectors without traversing the blocked segment (`test_dynamic_obstacle_detour_around_canteen`).

---

## 2. Explicit Non-Fabrication & Unverified Physical Audit Disclosures

To maintain strict academic and engineering integrity without claiming unverified compliance:

| Location / Feature | Modeled Geometric Representation | Official Audit Disclosure Status | Where Surfaced |
| :--- | :--- | :--- | :--- |
| **Canteen West Entry Ramp (`ACC_DINING_RAMP`)** | `1:14` schematic ramp deck with dual stainless handrails, posts, and top landing flush with double doors | **`UNVERIFIED`** — Physical slope and clear door width pending field measurement | `campus_accessibility.json`, `campus_entrances.json`, 3D plaque `"ACCESS RAMP (1:14 UNVERIFIED)"`, 3D Inspector, Canteen toast pill |
| **Canteen Double Doors (`ENT_DINING`)** | Modeled `3.4m` glazed double leaf entry doors | **`UNVERIFIED`** — Physical clear opening width (`clear_door_width_cm: null`) pending site audit | `campus_entrances.json`, `campus_buildings.json` |
| **Canteen Interior Aisles & Turning Circle** | `> 1.8m` central aisle strip & `1.5m` entry wheelchair turning circle (`14_canteen_wheelchair_circulation.png`) | **`APPROXIMATE`** — Conceptual functional layout modeled without surveyed interior plan | `campus_buildings.json`, 3D Inspector, HUD pill |
| **Canteen Food Menu Board** | Wall signboard above counter | **`UNVERIFIED PLACEHOLDER`** — Zero fabricated vendors, dishes, or prices (`contains_unverified_brands: false`) | 3D interior sign, `campus_buildings.json`, unit tests |
| **Hostels Twin Wings (`BLD_HOSTELS`)** | Two symmetrical multi-storey courtyard wings (`HOSTEL WING WEST` / `HOSTEL WING EAST`) | Verified unlabelled as Boys'/Girls' in aerial source imagery | `campus_buildings.json` description & Inspector |
