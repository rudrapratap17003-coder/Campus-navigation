# Phase 18 Architectural Design Report

**Project:** Accessible Campus Navigator — JAIN Global Campus  
**Module Scope:** [`modules/campus_architecture.py`](../../../modules/campus_architecture.py), [`modules/jain_digital_twin.py`](../../../modules/jain_digital_twin.py), [`data/campus/campus_buildings.json`](../../../data/campus/campus_buildings.json)  
**Verification Date:** 2026-11-29  

---

## 1. Architectural Strategy & Preserved Baseline

Phase 18 elevates the 11-building, 88-location, 130-pathway JAIN Global Campus digital twin from schematic volumes to coherent multi-tier architectural models using pure procedural Three.js r128 builders (`ArchBatchCollector`, `InstancedMesh`, `CanvasTexture` signage, shared PBR materials), while strictly preserving the underlying `79/106` FET+baseline graph and `88/130` expanded campus graph.

---

## 2. Tier 1 Flagship: FET 5-Floor Octagonal Engineering Complex (`BLD_FET`)

Implemented in `enhanceFetArchitecture(ctx)` and `get_phase18_architecture_spec()`:

| Architectural Component | Implementation Details | Verification Basis |
| :--- | :--- | :--- |
| **Grand South Portico & Fascia** | Double glazed entrance vestibule doors (`width=3.8m`), inner portico piers flanking concrete steps, `"FACULTY OF ENGINEERING & TECHNOLOGY"` fascia signboard (`z=44.12`) | Evacuation plans + visual elevation |
| **Divided Curtain-Wall Windows** | Exterior octagonal window bays (`4`-mullion bays + transom + stone sill) across floors `0F–4F`; inner courtyard clerestory bays (`1F–4F`) facing amphitheater | Visual elevation + schematic batching |
| **Animated Doors & Fire Exits** | Double red push-bar fire exits at East `(33.35, 0)` and North `(0, -33.35)`, West wheelchair ramp vestibule door `(-22.2, 24.4)`, and corridor-aligned room doors at radial corridor wall `r >= 20.8m` (zero walkway obstruction) | Evacuation plan exits + HUD toggle (`btn-doors-toggle`) |
| **Vertical Cores & Railings** | Bi-parting brushed-steel elevator doors across floors `0F–4F` at `(-6.0, 16.4)`, continuous stainless stair handrails across all 4 stairwells (`0F->4F`), and tempered-glass atrium balustrades (`r=15.6m`, `1F–4F`) | Visual inspection (`08_fet_interior_corridor.png`) |
| **Recessed Corridor Lighting** | `InstancedMesh` LED ceiling linear fixtures ring-distributed across corridor ceilings (`0F–3F`) | Procedural architectural detailing |

---

## 3. Tier 2 & Tier 3 Buildings (`enhanceSecondaryBuildings`)

Every remaining structure in the 11-building catalog receives tier-matched architectural articulation without replacing custom aerial silhouettes:

- **SBMJCE Dining Complex & Cafeteria (`BLD_DINING`):** Complete exterior colonnade + accessible ramp + cutaway skylight interior (detailed in [`PHASE_18_CANTEEN_INTERIOR_REPORT.md`](./PHASE_18_CANTEEN_INTERIOR_REPORT.md)).
- **Twin Courtyard Hostels (`BLD_HOSTELS`):** Double glazed wing doors, 3-storey divided window rows + sills on both courtyard wings, and `"HOSTEL WING WEST"` / `"HOSTEL WING EAST"` signboards. Wing gender designations remain explicitly marked unlabelled in source metadata.
- **Administration Block (`BLD_ADMIN`):** Double entrance doors, multi-pane horizontal executive glazing, and `"ADMINISTRATION BLOCK"` fascia board.
- **East Academic Complex (`BLD_EAST_ACADEMIC`), Colosseum Arena (`BLD_COLOSSEUM`), Aquatics Complex (`BLD_AQUATICS`), Aerospace Hangar (`BLD_AEROSPACE`), North Hostel Cluster (`BLD_HOSTEL_NORTH`), West Utility Yard (`BLD_WEST_SUBSTATION`):** Entrance doors, mullions, window bays, and signage aligned to aerial imagery coordinates.

---

## 4. Campus Environment, Lighting Presets & Camera Safety

- **Collision-Checked Landscaping (`isClearForLandscaping`):** Instanced trees (`treeCount=130`) and instanced perimeter shrubs (`<=85`) validate axis-aligned/radial separation from all 11 buildings, road segments, sports plazas, pond, and parking aprons so foliage never clips pathways or ramps.
- **Campus Infrastructure (`buildCampusEnvironmentInfra`):** `17` instanced campus streetlights, painted parking bays (`OUT_PARKING_ACC`, `OUT_FET_WEST_PARKING`), Cricket Stadium white sightscreen (`z=-121`), outdoor benches, and directional junction signposts.
- **Daylight Lighting Modes (`applyLightingPreset`):** Interactive HUD presets (`Morning`, `Afternoon`, `Evening`) modulating background/fog color, sun azimuth/intensity, hemisphere/ambient balance, ACES Filmic exposure, and evening streetlight luminaire emissive intensity.
- **Camera Bounds (`clampCameraBounds`):** Enforces `y >= 2.2m` floor clearance and `[−145..200] x [−190..195]` world bounds to prevent underground clipping.
