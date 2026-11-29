# Phase 17 — Interactive 2D Campus Map Report (`modules/indoor_map.py` & `pages/campus_map.py`)

## 1. Key Cartographic Enhancements

- **Full Campus Default Landing View:** Opening **Campus Map** with the expanded JAIN Global Campus dataset defaults directly to **`🌳 Complete Campus Overview (Outdoor & Buildings)`** (`floor_filter = -1`), presenting all `11` buildings, `7` roadways, `21` outdoor destinations, parkland, ponds, and sports courts before drilling into any single floor.
- **Aerial-Aligned North-Up Orientation:** `create_indoor_map_figure` sets `yaxis.range = [165, -162]` on `floor_filter = -1` so Northern complexes (`Cricket Oval`, `Aquatics Pool`, `North Hostels`) sit at the TOP of the screen and Southern features (`NH-948`, `Main Gate`, `South Parkland`) sit at the BOTTOM, matching 2D satellite imagery and 3D top-down orientation 1:1. A `🧭 N ↑` compass badge and `50 m` schematic scale bar anchor visual interpretation.
- **Architectural Polygon Footprints & Court Markings:**
  - True **Octagonal** outer & inner atrium rings for `BLD_FET`.
  - Twin courtyard U-wings rendered explicitly for `BLD_HOSTELS`.
  - Multi-wing courtyard footprint for `BLD_EAST_ACADEMIC`.
  - Cricket Stadium green oval turf, 30-yard dotted ring, and central clay wicket strip (`BLD_CRICKET`).
  - Terracotta hardcourt borders for `OUT_SPORTS_PLAZA` and twin `OUT_NORTH_COURTS`.
  - Reflective azure polygons for `WF_POND` (`OUT_CAMPUS_POND`) and `WF_POOL_BASIN` (`BLD_AQUATICS`).
- **10 Interactive Layer Toggles:** Users can filter campus visibility across `All Campus`, `Academic Buildings`, `Hostels`, `Food & Dining`, `Sports & Recreation`, `Roads`, `Pedestrian Pathways`, `Parking`, `Accessibility Infrastructure`, and `Gardens & Open Spaces`, while keeping active route paths and selected targets prioritized.
- **Multi-Plate Separation Fix (`All Campus & 5 FET Floors`):** Shifted FET Floor `0..4` schematic X offsets to `255..735` (`x_range = [-95, 790]`) so `BLD_EAST_ACADEMIC` (`x <= 153`) never collides with Floor 0 (`x >= 215`).
- **Synchronized 2D <-> 3D Inspector:** Selecting a building or facility surfaces Tier level, `Indoor Navigation Supported` status, 2D/3D coordinates, connected edges, **Nearby Campus Facilities**, and a 1-click **"🧊 3D View"** switch passing `st.session_state["selected_campus_target"]`.
