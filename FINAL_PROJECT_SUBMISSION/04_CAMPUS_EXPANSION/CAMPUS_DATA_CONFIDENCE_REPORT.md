# Phase 17 — Campus Spatial Data Verification & Confidence Report

## 1. Four-Level Verification Classification Summary

| Category | Total Count | `VERIFIED` (OSM / Survey) | `IMAGE_DERIVED` (Aerial / FET Plans) | `APPROXIMATE` (Scaled Connections) | `UNVERIFIED` (Excluded) |
|---|---|---|---|---|---|
| **Expanded Location Nodes** | `88` | `1` (`OUT_GATE_MAIN`) | `87` (`67` FET + `20` Outdoor) | `0` | `0` |
| **Pedestrian Pathways** | `130` | `0` | `106` | `24` (`CONN_EXP_*` & Outdoor Links) | `0` |
| **Campus Buildings / Complexes** | `11` | `0` | `10` (`Tier 1..3` aerial) | `1` (`BLD_AEROSPACE`) | `0` |
| **Campus Roadways** | `7` | `1` (`RD_NH948`) | `6` | `0` | `0` |

## 2. Honest Disclosure of Missing / Unverified Real-World Information

Strict scientific transparency was enforced across datasets, code, and UI disclaimers:
1. **Hostel Wing Identity (`Boys'` vs. `Girls'`):** Two symmetrical courtyard residential complexes (`132418.png`) and northern residential blocks (`132358.png`) are visibly present, **but no signage or text in the supplied images labels which building serves Boys vs. Girls**. Neither `campus_buildings.json` nor the UI invents gender designations.
2. **Interior Floor Plans Outside FET:** Only `BLD_FET` (`5` floors, `67` nodes) has verified evacuation floor diagrams (`WhatsApp Image 2026-10-15 ... .jpeg`). All `10` remaining buildings carry `indoor_navigation_supported = false` and support exterior/entrance approach navigation only.
3. **Medical / First-Aid Center & Dedicated Bus Pickup Bays:** No medical clinic label or formal bus shelter signage appears in the 9 reference images; these categories are documented as absent (`UNVERIFIED`) rather than fabricated.
4. **Court Sport Specificity:** Outdoor paved (`OUT_SPORTS_PLAZA`) and twin red-clay (`OUT_NORTH_COURTS`) courts are clearly visible in `132418.png` and `132358.png`, but without net labels they are modeled accurately as generic Outdoor Sports Plazas / Courts.
5. **Secondary Pipe Line Rd Gate Status:** Western road edge geometry (`RD_PIPELINE`) is modeled faithfully from `132358.png`, without inventing a functional security checkpoint gate node where access status is unknown.
