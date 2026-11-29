# Phase 19 Initial Audit & Zero-Regression Baseline

**Project:** Accessible Campus Navigator — JAIN Global Campus  
**Baseline Commit:** `06d481c0b35d1daa9fb17370471261a53280e1e8` (`origin/main` aligned, branch `main`)  
**Audit Date:** 2026-11-30  
**Baseline Verification:** `240 / 240` automated unit tests passing (`35.002 s`) · `modules.health` status `HEALTHY` (`18.68 ms`)

---

## 1. Current Navigation Capabilities Inventory

- **Spatial Network Models:**
  - `data/jain_global_campus.json`: `79` locations, `106` pathways across `BLD_FET` (`0F–4F`) and core quadrangle nodes.
  - `modules/campus_expansion.py` (`load_expanded_campus_map()`): `88` locations, `130` pathways across `11` buildings (`BLD_FET`, `BLD_DINING`, `BLD_HOSTELS`, `BLD_COLOSSEUM`, `BLD_CRICKET`, `BLD_AQUATICS`, `BLD_ADMIN`, `BLD_EAST_ACADEMIC`, `BLD_AEROSPACE`, `BLD_HOSTEL_NORTH`, `BLD_WEST_SUBSTATION`).
  - `data/campus_data.json`: `15` locations, `17` pathways schematic benchmark model.
- **Routing Algorithms ([`modules/route_finder.py`](../../modules/route_finder.py)):** Weighted Dijkstra (`distance` and `estimated_time`), unweighted BFS (`edge_count` hops), `wheelchair_accessible` filtering, dynamic `blocked_edges` / `blocked_nodes`, and multi-route alternatives.
- **Session & Turn-by-Turn Foundations ([`modules/navigation_session.py`](../../modules/navigation_session.py), [`modules/navigation_instructions.py`](../../modules/navigation_instructions.py)):** State machine (`IDLE`, `ROUTE_PREVIEW`, `NAVIGATING`, `PAUSED`, `FLOOR_TRANSITION`, `ARRIVED`, `REROUTING`, `NO_ACCESSIBLE_ROUTE`), bearing/turn-angle calculation on schematic grid coordinates (`compute_bearing_and_cardinal`, `compute_turn_angle`), and verified obstacle rescanning (`detect_and_handle_obstacles`).
- **2D / 3D Map & Explorer Sync ([`modules/indoor_map.py`](../../modules/indoor_map.py), [`modules/jain_digital_twin.py`](../../modules/jain_digital_twin.py)):** ID-based cross-page sync via `selected_campus_target`, `shared_route_spec`, `resolve_sync_target_ids()`, and `find_matching_dropdown_label()`.

---

## 2. Identified Implementation Gaps for Phase 19

| Capability Area | Current Baseline State | Phase 19 Architectural Requirement |
| :--- | :--- | :--- |
| **Outdoor GPS Positioning** | No browser `navigator.geolocation` integration; no permission/error state machine or jitter/accuracy filtering | Explicit-consent browser Geolocation (`getCurrentPosition`, `watchPosition`, `clearWatch`), honest accuracy radius display, signal-loss handling, and explicit calibration disclosure where GPS ↔ campus WGS84 transform is uncalibrated |
| **Indoor QR Checkpoints** | No `data/campus/campus_checkpoints.json`, no QR generator/validator, no camera scanning lifecycle | Validated checkpoint registry mapped to registered node IDs (proposed/generated until physical deployment), HMAC/token-validated resolution (no frontend secrets), browser camera scanner (`BarcodeDetector` + fallback manual checkpoint code) with strict `MediaStream` track stop cleanup |
| **Position Source Trust & Tracking** | `NavigationSession` advances steps only by manual button press (`step_forward`) or client animation | Dedicated `modules/position_tracking.py` separating GPS, discrete QR checkpoint confirmation (`QR CHECKPOINT CONFIRMED`), and manual selection (`MANUAL POSITION — NOT LIVE TRACKING`), preventing stale GPS from overriding newer QR indoor fixes and preventing uncalibrated reroute loops |
| **Coordinate Mapping Honesty** | Campus coordinates in `data/campus/campus_config.json` are `schematic aerial-scaled` metres centered at `BLD_FET` `(0,0)` with no verified surveyed WGS84 affine/GCP transform | Must NOT fabricate a surveyed GPS lat/lon bounding box; must expose an explicit calibration utility requiring opt-in surveyor GCPs (plus optional opt-in *Test Simulation* mode visibly tagged `TEST SIMULATION`) while seamlessly supporting QR + Manual positioning cleanly |
| **Intelligent Rerouting & Guidance** | `detect_and_handle_obstacles` only reacts to verified DB obstacles; off-route GPS deviation, cooldowns, and position-confidence checks do not exist | Dedicated `modules/route_recalculation.py` and `modules/navigation_guidance.py` enforcing deviation hysteresis, cooldown, `POSITION NEEDS CONFIRMATION` guard on low confidence, unverified accessibility warning separation (`ENT_DINING` / `ACC_DINING_RAMP`), and synced 2D/3D/Live UI state |
| **Dedicated Live Navigation UX & Audio** | No `pages/live_navigation.py` mobile-first turn-by-turn console and no Web Speech API / audio feedback engine | Add `pages/live_navigation.py` registered in `main.py`, optional user-triggered speech synthesis + mute/dedupe controls, live 2D accuracy/user/completed-vs-remaining traces, and live 3D `Follow User` / `Follow Route` / `Destination View` / `Overview` / `Free Camera` controls |

---

## 3. Accessibility, Compatibility & Security Constraints

1. **Zero Simulated-as-Real GPS:** Browser coordinates from test harnesses or opt-in demo mode MUST be labeled `SIMULATED TEST GPS — NOT REAL HARDWARE`.
2. **No Physical Deployment Claims:** Checkpoints in `data/campus/campus_checkpoints.json` will remain `"installation_status": "PROPOSED_NOT_INSTALLED"` unless physically verified on campus; unverified canteen ramp/door status from Phase 18 (`UNVERIFIED`) must remain preserved.
3. **Browser Compatibility:** Headless / desktop / mobile browsers lacking `BarcodeDetector` must work smoothly with interactive QR image upload / pure-JS or manual checkpoint code entry, and Web Speech calls must safely no-op if `speechSynthesis` is unsupported.
4. **Privacy & Secret Safety:** No GPS tracking or camera stream may auto-start on page load; streams/watchers must clean up on close/unload/stop; no live user coordinates may be written to server logs or persistent history by default; any token HMAC key uses `os.environ` only (never hardcoded secrets).
