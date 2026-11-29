# First-Person 3D Campus Navigation — Implementation Report

**Project:** Accessible Campus Navigator — JAIN Global Campus Digital Twin  
**Repository Branch:** `main`  
**Verification Date:** 2026-11-30  

---

## 1. Overview

This milestone upgrades the Three.js JAIN Global Campus 3D Digital Twin to support an interactive **First-Person Perspective (FPP)** walkthrough and multi-mode route camera system integrated directly with the authoritative Python navigation engine (`RouteFinder`, `NavigationSession`, `build_phase19_guidance`, and `get_jain_3d_route_data`).

Clicking **START CALCULATING** on [3d_campus_map.py](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/pages/3d_campus_map.py) computes the accessible path, builds a threshold-aligned FPP trajectory via `build_first_person_route_plan`, switches into **First-Person Perspective** at human eye height (`1.68 m`, `75°` FOV) oriented along the initial travel heading, and readies the walkthrough HUD (`READY TO WALK`).

---

## 2. Core Components Implemented

### 2.1 Python Trajectory & Threshold Planner — [first_person_navigation.py](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/modules/first_person_navigation.py)
- **`DEFAULT_EYE_HEIGHT_M = 1.68`**, **`DEFAULT_FPP_FOV_DEG = 75`**, **`DEFAULT_WALK_SPEED_MPS = 1.38`**.
- **`compute_yaw_radians(from_xz, to_xz)`**: Computes camera rotation about `+Y` matching Three.js camera forward `-Z` (`atan2(-dx, -dz)`).
- **`build_first_person_route_plan(...)`**:
  - Converts graph route waypoints and step metadata into arc-length-parameterized `track_points` with cumulative metric distances (`cum_dist_m`).
  - Inserts door/ramp thresholds for wall-free traversal:
    - **SBMJCE Dining Complex (`OUT_DINING_COMPLEX`) as destination**: routes via `CANTEEN_PLAZA` `(65.0, 0.16, 35.2)` -> `CANTEEN_DOORS` `(65.0, 0.36, 30.8)` -> `CANTEEN_AISLE` `(65.0, 0.36, 22.5)` -> `CANTEEN_COUNTER_VIEW` `(65.0, 0.36, 20.0)` with `open_doors=True` and `canteen_interior=True`.
    - **Pass-by Canteen routes**: routes along exterior colonnade waypoint `CANTEEN_PLAZA_BYPASS` without entering the dining hall.
    - **FET Main Entrance & Elevator**: inserts `FET_PORTICO` / `FET_DOOR_THRESHOLD` or `FET_WEST_RAMP` / `FET_WEST_ENTRY` / `FET_WEST_RAMP_TOP` transitions and tracks `segment_kind` (`start`, `walk`, `ramp`, `elevator`, `stairs`, `enter_building`, `exit_building`, `canteen_approach`, `canteen_entrance`, `canteen_interior`, `arrive`).
    - **Tier 2/3 Exterior-Only Buildings (`EXTERIOR_ONLY_BUILDINGS`)**: flags `is_exterior_only_dest=True` and suffixes `EXTERIOR_APPROACH_ONLY:<id>` so unmodeled interiors are never fabricated.

### 2.2 Three.js Camera Controller & Procedural Human Rig
Injected cleanly into [jain_digital_twin.py](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/modules/jain_digital_twin.py) via `get_first_person_hud_css()`, `get_first_person_hud_html()`, and `get_first_person_threejs_code()`:
- **Camera Controller API (`window.__CAMPUS_FPP_CONTROLLER`)**:
  - `enableFirstPersonMode`, `disableFirstPersonMode`, `setFirstPersonPosition`, `seekRouteDistance`, `seekRouteFraction`, `updateFirstPersonCamera`, `followNavigator`, `setFirstPersonDirection`, `resetFirstPersonCamera`, `switchCameraMode`, `startWalking`, `pauseWalking`, `resumeWalking`, `endNavigation`, and `getState`.
- **5 Seamless Camera Modes** (switching modes preserves route progress without recalculating paths):
  - `first_person` (`75°` FOV, human eye height `1.68 m`, orbit controls disabled, body mesh hidden while keeping shadow disc & subtle animated lower-corner hands when walking and `isReducedMotion` is false).
  - `third_person` (`58°` FOV trailing camera following behind/above visible articulated human rig).
  - `follow_route` (`45°` FOV orbit target tracking navigator along active route spline; releasing cleanly into `free_camera` on manual OrbitControls drag).
  - `free_camera` (`45°` FOV unrestricted OrbitControls).
  - `overview` (`45°` FOV full-campus framing via `Overview` / `Return to Campus Overview`).
- **Procedural Articulated Navigator (`createHumanNavigatorModel`) & `updateNavigatorWalkCycle`**:
  - Articulated leg hip pivots (`leftLegPivot`, `rightLegPivot`), arm shoulder pivots (`leftArmPivot`, `rightArmPivot`), torso, backpack accent, head visor, shadow disc, and camera-attached FPP hands (`fpHandsGroup`). Limb oscillation stops smoothly when paused, riding the FET elevator, or arrived.
- **Unobstructed Immersive View & Marker Visibility**:
  - Hides static `navAvatarGroup`, `routeStartPinMesh`, close `OUT_GATE_MAIN` markers, close `routeDestPinMesh` (`< 9.0 m`), and close sprites (`< 16.5 m` in `updateSmartLabels`) during FPP/TPP so the forward view and Third-Person view remain uncluttered, while automatically restoring them in `Overview` / `Follow Route`.
  - During `first_person` approach and interior traversal of `OUT_DINING_COMPLEX`, opens the glass double doors (`targetDoorsOpen = 1.0`) and hides the exterior block/roof obstruction so the tiled dining aisle, tables, chairs, menu board, and Food Serving Counter render directly from eye level.
  - Dynamically adjusts `#fpp-nav-hud` top padding on desktop using `.hud-bar-top` measured height (`getBoundingClientRect().height + 16`) and collapses `#group-cameras` (and mobile `.hud-bar-top`) when FPP HUD is open to prevent UI overlap across desktop and mobile viewports.

### 2.3 Positioning Separation, Lifecycle Cleanup & Streamlit Controls
- **Strict Mode Separation**: Displays **`SIMULATED WALKTHROUGH — NOT LIVE POSITIONING`** when driving simulated playback, reserving **`LIVE GPS / QR POSITIONING`** and **`LIVE QR CHECKPOINT ANCHORED`** strictly for real active non-simulated fixes in [3d_campus_map.py](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/pages/3d_campus_map.py#L745-L763), and showing **`LOW CONFIDENCE — CONFIRM POSITION`** when GPS accuracy is worse than `25 m` or flagged `confidence == 'low'`.
- **Animation Lifecycle Cleanup**: `shutdownTwinResources()` cancels active animation frames via `cancelAnimationFrame(animFrameId)` and unregisters resize listeners alongside `disposeSceneResources(scene, renderer)`.
- **UI Entry Points**:
  - **🚀 START CALCULATING** (`btn_start_calculating`) in [3d_campus_map.py](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/pages/3d_campus_map.py) triggers route calculation, verifies `nav_session.route and nav_session.route.success`, sets `fpp_auto_enter = True` and `fpp_camera_mode = "first_person"`, and resets manual camera overrides when route dropdown inputs change before recalculating.
  - **👁️ Enter First-Person 3D** button in [navigation.py](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/pages/navigation.py) hands off calculated routes directly to 3D First-Person Navigation.

---

## 3. Automated Verification Summary

- **Unit & Integration Test Suite (`tests/test_phase20_first_person_navigation.py`):**
  - Verifies realistic eye height (`1.68 m`) and FOV (`75°`), Three.js yaw math (`compute_yaw_radians`), Canteen Plaza/Doors/Aisle/Serving Counter thresholds, FET multi-floor elevator progression, `CANTEEN_PLAZA_BYPASS` and `EXTERIOR_ONLY_BUILDINGS` handling, obstacle detour rerouting, `LIVE_POSITIONING` vs `SIMULATED_WALKTHROUGH` separation, Node.js (`node --check`) syntax validation of the compiled HTML `<script>`, `NavigationSession.route` preview integrity, and `check_system_health()` (`HEALTHY`, zero issues).
- **Live Edge CDP Browser Verification:** Full 18-screenshot walkthrough, console/exception audit (`0` errors, `0` exceptions), and responsive viewport audit (`0 px` overflow across `1366x768`, `768x1024`, `360x800`, `390x844`) recorded in [BROWSER_VERIFICATION_EVIDENCE.md](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/BROWSER_VERIFICATION_EVIDENCE.md) and [CDP_FPP_VERIFICATION.json](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/CDP_FPP_VERIFICATION.json).
