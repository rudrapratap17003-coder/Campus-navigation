# Phase 19 Report — Accessibility Modes & Audit Honesty

**Project:** Accessible Campus Navigator — JAIN Global Campus  
**Module Coverage:** [`modules/route_recalculation.py`](../../modules/route_recalculation.py), [`modules/navigation_guidance.py`](../../modules/navigation_guidance.py), [`pages/live_navigation.py`](../../pages/live_navigation.py)

---

## 1. Routing Accessibility Modes

| Mode Key | Routing Behavior | Physical Audit Policy |
| :--- | :--- | :--- |
| `wheelchair` | Excludes non-wheelchair edges and staircases; uses ramps & elevators (`OUT_FET_WEST_RAMP`, `FET_0F–4F_ELEVATOR`) | Permits campus connections with explicit warning banner on unverified segments (e.g., Dining Complex ramp) |
| `step_free` | Enforces step-free corridor and vertical elevator transitions | Preserves explicit verification notice when unverified segments appear |
| `shortest_verified_accessible` | Blocks staircase edges **and** filters out any node/edge tagged `UNVERIFIED` or in `UNVERIFIED_AUDIT_NODES` (`OUT_DINING_COMPLEX`) | Strictly refuses unverified corridors cleanly with clear explanation |
| `standard` | Standard pedestrian routing across corridors, plazas, and stairs | Discloses stairs vs step-free differences clearly in guidance steps |

## 2. Preserved Phase 18 Field Audit Disclosure (`OUT_DINING_COMPLEX`)

- In compliance with physical survey truthfulness rules carried forward from Phase 18:
  - `OUT_DINING_COMPLEX` (SBMJCE Dining Complex / Canteen) keeps its `UNVERIFIED` schematic ramp/door warning across route guidance steps (`GuidanceStep.accessibility_advisory`), 2D/3D overlays, and live banners.
  - Selecting `shortest_verified_accessible` blocks routes relying on `OUT_DINING_COMPLEX` rather than overstating unverified accessibility compliance.

## 3. UI & Mobile Assistive Usability

- **Large Touch Targets (`>= 44 px` height on `max-width: 768px`):** Primary controls (`Start Navigation`, `Pause`, `Next Waypoint`, `Confirm Manual Position`, `Select`) stack vertically cleanly on small phone viewports (`360x800`, `390x844`, `412x915`).
- **Reduced Motion & Cognitive Clarity:** Color status cues are paired with clear uppercase text labels (`NAVIGATING`, `ARRIVED`, `DEVIATION DETECTED`, `MANUAL POSITION`) and explicit step icons so state never relies purely on color or animation.
