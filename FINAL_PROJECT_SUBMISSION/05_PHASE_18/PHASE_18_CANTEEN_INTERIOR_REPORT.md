# Phase 18 Canteen Exterior & Interior Architectural Report

**Building:** SBMJCE Dining Complex & Cafeteria (`BLD_DINING` / `OUT_DINING_COMPLEX`)  
**Coordinates:** Center `(65.0, 20.0)` · Footprint `36.0 m × 22.0 m × 9.0 m`  
**Honesty Status:** Exterior Massing: `IMAGE_DERIVED` · Interior Layout: `APPROXIMATE` · Ramp/Door Physical Audit: `UNVERIFIED`

---

## 1. Exterior Architecture

Built cleanly inside `buildCanteenComplex(bld, bGroup)` in [`modules/campus_architecture.py`](../../../modules/campus_architecture.py):

- **Colonnade Porch & Signboard:** Four stone-finish porch piers supporting a terracotta canopy overhang with high-contrast `"CANTEEN · SBMJCE DINING HALL"` signage (`640×96` CanvasTexture).
- **Double Glazed Entrance Doors:** Centered wide south entry vestibule (`3.4m` overall double glazed leaf assembly) animated via the HUD `Doors` toggle (`animatedDoorsList`), opening cleanly to reveal interior aisle flow.
- **Fenestration & Patio Seating:** Divided exterior window bays with aluminum mullions and projecting sills on south, east, and west elevations, flanked by exterior café tables on the east plaza apron.
- **Schematic Entry Ramp:** Dedicated `1:14` schematic wheelchair ramp along the west edge of the porch with dual stainless handrails, posts, level deck transition, and signage plaque explicitly labeled `"ACCESS RAMP (1:14 UNVERIFIED)"`.

---

## 2. Cutaway Roof & Interior Environment

Activating **`Canteen Interior`**, **`Dining`**, **`Counter`**, or **`Canteen Cutaway`** toggles `canteenRoofGroup.visible` off (and hides the centered `OUT_DINING_COMPLEX` node marker/label during interior inspection) to expose the conceptual interior functional zoning:

| Interior Element | Specification | Verification Disclosure |
| :--- | :--- | :--- |
| **Flooring & Central Aisle** | Light porcelain tile slab with `2.4m` dark terrazzo central circulation runner (`> 1.8m` aisle clearance from doors to counter) | `APPROXIMATE` functional model |
| **Wheelchair Turning Zone** | `1.5m` emerald safety inlay turning circle inside south accessible entry vestibule (`14_canteen_wheelchair_circulation.png`) | `UNVERIFIED` pending on-site measurement |
| **Dining Furniture** | `10` maple-top tables (`5` per side wing, keeping `abs(x) >= 5.0m`) + `40` teal individual chairs rendered via a single `InstancedMesh` + batched table legs | `APPROXIMATE` furniture count |
| **Food Serving Counter & Kitchen** | `19.5m` granite counter base, stainless steel service top, tempered glass sneeze guard, 5 steam tray insets, rear kitchen stainless prep benches, waste sorting bins | `APPROXIMATE` counter zone |
| **Signage & Menu Board** | Overhead `"FOOD SERVING COUNTER"` and `"MENU BOARD (UNVERIFIED PLACEHOLDER)"` (`contains_unverified_brands: false`) | Zero invented brands, menus, or prices |

---

## 3. Canteen Camera Presets & Visual Audit

Dedicated one-click HUD presets ensure effortless spatial inspection:
- **`Canteen`** (`09_canteen_exterior.png`): Exterior elevation, colonnade, patio seating, skylight roof, and non-blocking honesty toast pill.
- **`Canteen Entry`** (`10_canteen_accessible_entrance.png`): Framed view of open double doors, shaded portico columns, windows, and `1:14` schematic ramp with `"ACCESS RAMP (1:14 UNVERIFIED)"` sign.
- **`Canteen Interior`** (`11_canteen_interior_overview.png`): Top-oblique cutaway revealing full zoning, aisle clearance, seating, and serving counter.
- **`Dining`** (`12_canteen_tables_chairs.png`, `14_canteen_wheelchair_circulation.png`): Close-up inspection of tables, instanced chairs, and wheelchair circulation aisles.
- **`Counter`** (`13_canteen_serving_counter.png`): Close-up of serving counter, glass sneeze guard, steam trays, kitchen benches, and unverified menu board placeholder.
