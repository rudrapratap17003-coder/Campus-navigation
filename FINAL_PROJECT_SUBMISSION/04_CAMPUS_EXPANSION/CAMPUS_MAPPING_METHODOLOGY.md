# Phase 17 — Campus Mapping & Aerial Reconstruction Methodology

## 1. Evidence-Driven Mapping Pipeline

Rather than inventing synthetic campuses or hypothetical room plans, every structure, roadway, court, garden, and pathway added in Phase 17 was derived directly from project assets in `assets/floor_plans/` and anchored against the verified baseline graph (`data/jain_global_campus.json`):

1. **FET Micro-Site & Loop Aerial Frame (`Screenshot 2026-11-21 132059.png`):**
   - Confirmed the octagonal annular perimeter of `BLD_FET` (`radius ≈ 40m`), central open amphitheater, perimeter loop drive (`RD_FET_LOOP`), FET West Drop-off Parking Bay (`OUT_FET_WEST_PARKING`), and northwest electrical substation (`OUT_WEST_SUBSTATION` / `BLD_WEST_SUBSTATION`).
2. **Campus Wide Overview Frame (`Screenshot 2026-11-21 132358.png`):**
   - Established global North-South / East-West spatial relationships: `NH-948 Kanakapura Highway` (`RD_NH948`, `z ≈ 148m`) along the Southern border, `Pipe Line Road` (`RD_PIPELINE`, `x ≈ -78m`) along the Western edge, `Main Entrance Gate` (`OUT_GATE_MAIN`, `(20, 140)`) opening North via `Entrance Avenue` (`RD_ENTRANCE_AVE`) past the South Parkland (`OUT_GARDEN_PARK`) and Retention Pond (`OUT_CAMPUS_POND`), up past `FET` into the North Recreation Lawn (`OUT_CENTRAL_LAWN`), `North Twin Red-Clay Courts` (`OUT_NORTH_COURTS`), `Cricket Stadium Oval` (`BLD_CRICKET`), `JIRS Swimming Pool` (`BLD_AQUATICS`), `North Residential Hostel Cluster` (`BLD_HOSTEL_NORTH`), `The Colosseum` (`BLD_COLOSSEUM`), and the `East Global Campus Complex` (`BLD_EAST_ACADEMIC`).
3. **East Central Sports, Dining & Hostel Frame (`Screenshot 2026-11-21 132418.png`):**
   - Revealed the exact spatial stack east of FET: `Sbmjce Dinning Hall` (`BLD_DINING`, `(65, 20)`), directly North the open terracotta-bordered `Sports Playground Plaza` (`OUT_SPORTS_PLAZA`, `(65, -5)`), and East/North-East the `Twin Symmetrical Multi-Wing Courtyard Hostels` (`BLD_HOSTELS`, `(108, -20)`).
4. **Eastern Academic Cluster Close-up (`Screenshot 2026-11-21 132429.png`):**
   - Guided Tier 3 multi-wing modeling of `BLD_EAST_ACADEMIC` (`(132, 32)`): North-South academic wing connected via a central link bridge to a wider multi-bay auditorium/hall wing.
5. **Five Official FET Evacuation Route Plans (`WhatsApp Image 2026-10-15 ... .jpeg`):**
   - Preserved all `67` Tier 1 indoor FET nodes (`Floors 0..4`), octagonal corridors, central amphitheater, elevator core (`(-6, 18)` invariant across all 5 levels), and four cardinal stairwells.

## 2. Three-Tier Fidelity Policy

- **Tier 1 (`BLD_FET`):** Full 5-floor indoor room geometry, procedural interior furnishings, cutaway walls, exploded floor stacking, and room-to-room routing (`indoor_navigation_supported = true`).
- **Tier 2 (`BLD_HOSTELS`, `BLD_DINING`, `BLD_COLOSSEUM`, `BLD_CRICKET`, `BLD_AQUATICS`, `BLD_ADMIN`):** Detailed multi-wing / architectural exterior silhouettes matched visually to aerial photographs, with verified entrance/approach navigation (`indoor_navigation_supported = false`).
- **Tier 3 (`BLD_EAST_ACADEMIC`, `BLD_AEROSPACE`, `BLD_HOSTEL_NORTH`, `BLD_WEST_SUBSTATION`):** Clean exterior zone massing, roads, court markings, green spaces, and retention pond providing complete campus visual continuity.
