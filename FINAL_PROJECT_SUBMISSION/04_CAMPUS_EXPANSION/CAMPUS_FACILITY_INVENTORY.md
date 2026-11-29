# JAIN Global Campus — Comprehensive Facility & Asset Inventory (Phase 0 Audit)

- **Audit Date:** 2026-11-29
- **Primary Aerial Evidence:** `assets/floor_plans/Screenshot 2026-11-21 132059.png`, `132358.png`, `132418.png`, `132429.png`
- **Primary Indoor Evidence:** `assets/floor_plans/WhatsApp Image 2026-10-15 at 1.53.06 PM.jpeg`, `(1).jpeg`, `(2).jpeg`, `1.53.07 PM.jpeg`, `(1).jpeg`
- **Baseline Structured Graph:** `data/jain_global_campus.json` (`79` core locations: `67` indoor FET + `12` outdoor; `106` pathways)
- **Confidence Classification Legend:** `VERIFIED` (OSM / surveyed anchor), `IMAGE_DERIVED` (directly observable in project aerial photos or evacuation floor plans), `APPROXIMATE` (scaled schematic distance/footprint without survey blueprint), `UNVERIFIED` (uncertain / unlabelled in available imagery)

---

## 1. Missing Source Materials Explicitly Required Before Naming Unverified Details

No existing aerial photo, evacuation plan, or JSON metadata in the repository identifies or provides internal dimensions for:
1. **Boys' vs. Girls' Hostel Wing Identification:** Twin rectangular courtyard dormitories north of `Sbmjce Dinning Hall` (`132418.png`) and northern orange-roofed residential clusters (`132358.png`) are visibly present, **but no signage or floor plan specifies which wing is Boys' Hostel vs. Girls' Hostel**. Modeled transparently as Student Hostel Complex (North/East Wings) without fabricating gender labels.
2. **Interior Floor Plans of Non-FET Buildings:** Hostels, SBMJCE Dining Hall, Colosseum Arena, JIRS Aquatics Center, Administration Block, and East Academic Cluster lack interior room blueprints -> Tier 2/3 exterior massing & outdoor entrance navigation only (`indoor navigation supported = False`).
3. **Medical / First-Aid Facility, Bus Drop-Off Bay, Secondary Perimeter Gates, & Specific Court Markings:** No signed medical room, campus bus shelter label, or gated secondary checkpost appears in the 9 reference images.
4. **Unnamed Eastern & Northern Edge Compounds (`132358.png` far right):** Two institutional/residential quad compounds appear near the eastern edge boulevard without map labels -> require a campus directory key or labeled site map from the user before naming.

---

## 2. Facility Audit Checklist (All 30 Requested Categories)

| # | Facility ID | Facility Name | Category | Location `(x, y / z)` / Scope | Source Image or Document | Data Confidence | Mapping Status | Indoor Geometry | Indoor Navigation |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `BLD_FET` (`FET_*`) | Faculty of Engineering & Technology (FET) 5-Floor Building | Academic Main Building | `(0.0, 0.0)` · Floors `0..4` (`67` indoor rooms/cores) | `132059.png` + all `5` WhatsApp evacuation plans | `IMAGE_DERIVED` | Mapped (Existing Tier 1) | Yes (`5` floors) | **Yes** (`0F..4F`) |
| 2 | `BLD_ADMIN` / `OUT_ADMIN_BLOCK` / `OUT_EAST_ACADEMIC` / `BLD_AEROSPACE` | Administration Block & East Global Campus Academic Complex | Other Academic & Admin Buildings | `(45, 60)`, `(135, 35)`, `(-60, -40)` | `132358.png`, `132429.png`, `jain_global_campus.json` | `IMAGE_DERIVED` / `APPROXIMATE` | Mapped (Tier 2/3 Exterior) | No | No |
| 3 | `BLD_HOSTELS` / `OUT_HOSTEL_BLOCKS` / `OUT_HOSTEL_NORTH_CLUSTER` | Student Residential Hostels (Courtyard Wings & North Clusters) | Hostels | `(95, -28)` twin wings; `(45, -135)` north cluster | `132418.png`, `132358.png` | `IMAGE_DERIVED` | Mapped (Tier 2 Exterior) | No | No |
| 4 | *Unverified Label* | Boys' Hostel (wing designation unlabelled) | Hostel Wing | Wing identity unconfirmed in imagery | `132418.png`, `132358.png` | `UNVERIFIED` | **Excluded / Requested** | No | No |
| 5 | *Unverified Label* | Girls' Hostel (wing designation unlabelled) | Hostel Wing | Wing identity unconfirmed in imagery | `132418.png`, `132358.png` | `UNVERIFIED` | **Excluded / Requested** | No | No |
| 6 | `BLD_DINING` / `OUT_DINING_COMPLEX` | SBMJCE Dining Complex & Canteen (`Sbmjce Dinning Hall`) | Canteen / Dining | `(65.0, 20.0)` | `132418.png`, `132358.png` | `IMAGE_DERIVED` | Mapped (Tier 2 Courtyard) | No | No |
| 7 | `OUT_DINING_COMPLEX` | Campus Food Court & Dining Terrace (combined w/ `BLD_DINING`) | Cafeteria | `(65.0, 20.0)` (single labeled dining structure) | `132418.png` | `IMAGE_DERIVED` | Mapped (Combined w/ #6) | No | No |
| 8 | `OUT_SPORTS_PLAZA` | Central Open Sports Playground & Hardcourt Plaza | Main Playground | `(65.0, -5.0)` directly N of `Sbmjce Dinning Hall` | `132418.png` | `IMAGE_DERIVED` | **Added in Phase 17** | Exterior Court | Outdoor Only |
| 9 | `BLD_CRICKET` / `BLD_COLOSSEUM` / `BLD_AQUATICS` | Cricket Stadium Oval, The Colosseum Arena, JIRS Aquatics Pool | Sports Grounds | `(30,-95)`, `(95,-65)`, `(-20,-110)` | `132358.png`, `jain_global_campus.json` | `IMAGE_DERIVED` | Mapped (Tier 2/3) | No | No |
| 10 | `OUT_NORTH_COURTS` | North Twin Red-Clay Outdoor Courts | Outdoor Courts (Sport unlabelled) | `(58.0, -58.0)` between central lawn & Colosseum | `132358.png` | `IMAGE_DERIVED` | **Added in Phase 17** (generic court; basketball vs tennis unconfirmed) | Exterior | Outdoor Only |
| 11 | `OUT_SPORTS_PLAZA` / `OUT_NORTH_COURTS` | Open Paved & Clay Sports Courts (specific volleyball net unconfirmed) | Volleyball Court | Part of marked court surfaces | `132418.png`, `132358.png` | `APPROXIMATE` | Represented via Court Zones | Exterior | Outdoor Only |
| 12 | `OUT_PARKING_ACC` / `OUT_FET_WEST_PARKING` | Designated Accessible Parking Zone A & FET West Lot | Parking Areas | `(25, 105)`, `(-45, -10)` | `132358.png`, `132059.png` | `IMAGE_DERIVED` | Mapped + West Lot Expanded | Exterior | Outdoor Only |
| 13 | `OUT_GATE_MAIN` | Main Campus Entrance Gate (NH-948 / Kanakapura Rd) | Main Entrance Gate | `(20.0, 140.0)` | OSM landmark + `132358.png` | `VERIFIED` | Mapped | Gatehouse Exterior | Outdoor Only |
| 14 | *Unverified Gate* | Secondary Perimeter / Pipe Line Rd Access Spur | Secondary Gates | Western farm access visible on Pipe Line Rd; gate status unverified | `132358.png` | `UNVERIFIED` | **Road Drawn Only (No Fake Gate)** | No | No |
| 15 | `BLD_ADMIN` / `OUT_ADMIN_BLOCK` | Administration & Student Affairs Block | Administrative Buildings | `(45.0, 60.0)` | `132358.png`, `jain_global_campus.json` | `IMAGE_DERIVED` | Mapped (Tier 2 Exterior) | No | No |
| 16 | `FET_1F_LIBRARY` / `FET_4F_PG_LIBRARY` | Departmental Library (`1F`) & PG Digital Archives (`4F`) | Library | Inside FET Building (`(0, -24)` on 1F & 4F) | FET 1F & 4F Evacuation Plans | `IMAGE_DERIVED` | Mapped (`BLD_FET`) | Yes | **Yes** |
| 17 | `BLD_COLOSSEUM` / `FET_G_AMPHI_STAGE` | The Colosseum Function Hall (`OUT`) & FET Open Amphitheater | Auditorium | `(95, -65)` outdoor; `(0, 0)` FET Courtyard | `132358.png`, `132059.png`, FET Plans | `IMAGE_DERIVED` | Mapped | FET Only | FET Courtyard |
| 18 | `FET_G_SEMINAR_01` / `FET_4F_CONF_HALL` | Visvesvaraya Seminar Hall (`0F`) & Ramanujan Conference Hall (`4F`) | Seminar Halls | Inside FET Building | FET 0F & 4F Evacuation Plans | `IMAGE_DERIVED` | Mapped (`BLD_FET`) | Yes | **Yes** |
| 19 | `FET_*_LAB*` / `OUT_AEROSPACE_LABS` | 12+ Indoor FET Labs (CS, Data, AI, Cyber, VLSI, Mech, Civil, Robotics, HPC, Quantum) + Aerospace Hangar | Laboratories | Floors `0..4` + `(-60, -40)` | FET Plans + `132429.png` | `IMAGE_DERIVED` | Mapped | FET (`0..4F`) | **Yes (FET)** |
| 20 | `OUT_GARDEN_PARK` / `OUT_CENTRAL_LAWN` / `OUT_LAKE_POND` | South Campus Green Parkland, Retention Pond & North Sports Lawn | Gardens & Green Spaces | `(-15, 90)`, `(15, -45)`, `(-35, 95)` | `132358.png` | `IMAGE_DERIVED` | **Added in Phase 17** | Exterior Green | Outdoor Only |
| 21 | `CONN_OUT_*` / `FET Perimeter Walkways` | Pedestrian Quadrangle Promenades & Connector Paths | Walking Paths | Network across all campus zones | `132358.png`, `132418.png` | `APPROXIMATE` | Mapped + Expanded | Exterior | Outdoor Only |
| 22 | `RD_NH948`, `RD_LOOP`, `RD_SPINE`, `RD_EAST` | NH-948 Kanakapura Rd, Pipe Line Rd, FET Loop Road & Campus Spine Boulevard | Internal Roads | Mapped from road geometry in `132358.png` & `132059.png` | `132358.png`, `132059.png` | `IMAGE_DERIVED` | **Added (2D & 3D)** | Road Layer | Curb/Walkway Nav |
| 23 | *Unverified Zone* | Dedicated Bus Pickup / Drop-Off Bays | Transit Facility | Avenue turnaround exists near Gate/Quad; no verified bus-bay signage | `132358.png` | `UNVERIFIED` | **Excluded / Requested** | No | No |
| 24 | `OUT_GATE_MAIN` / `OUT_WEST_ANNEX` | Main Gate Security Post (`OUT_GATE_MAIN`) & West Utility Annex (`(-55, -20)`) | Security / Utilities | `(20, 140)` Main Gate; `(-55, -20)` substation | `132358.png`, `132059.png`, `132418.png` | `VERIFIED` / `IMAGE_DERIVED` | Mapped | Exterior Only | Outdoor Only |
| 25 | *Not Identified* | Campus Medical / First-Aid Center | Healthcare | Not labelled in any aerial image or evacuation plan | All 9 assets checked | `UNVERIFIED` | **Excluded / Requested** | No | No |
| 26 | `OUT_QUAD_CENTRAL` / `FET_*_CONCOURSE` | Central Quadrangle Plaza, FET Amphitheater & Student Lounge Areas | Common Facilities | `(30, 60)` & `FET 0F..3F` | `132358.png`, FET Plans | `IMAGE_DERIVED` | Mapped | Partial (FET) | **Yes** |
| 27 | `FET_*_RESTROOM*` | Accessible Sanitary Facilities across all 5 FET floors | Washrooms | `FET 0F..4F` | All 5 FET Evacuation Plans | `IMAGE_DERIVED` | Mapped (`BLD_FET`) | Yes (`5` floors) | **Yes (FET)** |
| 28 | `OUT_FET_WEST_RAMP`, `OUT_FET_FRONT_PORTICO`, `FET_G_FIRE_EXIT_EAST` | Accessible ADA Ramps (`1:14`), Automatic Doors & Portico Entries | Accessible Entrances & Ramps | `(-18, 22)`, `(10, 28)`, East Exits | `132059.png`, `1.53.06 PM.jpeg` | `IMAGE_DERIVED` | Mapped | Partial | **Yes** |
| 29 | `FET_0F_ELEVATOR` .. `FET_4F_ELEVATOR` | Main Accessible 5-Floor Elevator Core (`110cm` doors, Braille) | Elevators | `(-6.0, 18.0)` across Levels `0..4` | All 5 FET Evacuation Plans | `IMAGE_DERIVED` | Mapped (All `5` tiers) | Yes | **Yes** |
| 30 | `OUT_WEST_SUBSTATION`, `OUT_EAST_ACADEMIC` | West Electrical Substation & East Global Campus Multi-Wing Cluster | Other Landmarks | `(-48, -22)`, `(135, 35)` | `132059.png`, `132418.png`, `132429.png`, `132358.png` | `IMAGE_DERIVED` | **Added in Phase 17 (Tier 3)** | No | Outdoor Only |
