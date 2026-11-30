"""First-Person 3D Walkthrough Trajectory & Camera Specification Builder.

Connects calculated Python route paths (`get_jain_3d_route_data`) and Phase 19
accessible guidance (`build_phase19_guidance`) to the Three.js First-Person
Perspective (FPP) controller while strictly separating demonstration walkthroughs
from live GPS/QR positioning.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

from modules.campus_map import CampusMap
from modules.navigation_guidance import UNVERIFIED_AUDIT_NODES, build_phase19_guidance

# Default realistic human first-person optical & movement parameters
DEFAULT_EYE_HEIGHT_M: float = 1.68
DEFAULT_FPP_FOV_DEG: int = 75
DEFAULT_WALK_SPEED_MPS: float = 1.38

# Tier 2/3 complexes that terminate at exterior verified approaches (no invented interiors)
EXTERIOR_ONLY_BUILDINGS: set[str] = {
    "BLD_HOSTELS",
    "BLD_COLOSSEUM",
    "BLD_CRICKET",
    "BLD_AQUATICS",
    "BLD_ADMIN",
    "BLD_EAST_ACADEMIC",
    "BLD_AEROSPACE",
    "BLD_HOSTEL_NORTH",
    "BLD_WEST_SUBSTATION",
}


def compute_yaw_radians(from_xz: Tuple[float, float], to_xz: Tuple[float, float]) -> float:
    """Compute heading yaw around +Y axis in Three.js (-Z North, +X East) coordinates."""
    dx = float(to_xz[0]) - float(from_xz[0])
    dz = float(to_xz[1]) - float(from_xz[1])
    if abs(dx) < 1e-6 and abs(dz) < 1e-6:
        return 0.0
    # Three.js perspective camera looks down local -Z; yaw = atan2(-dx, -dz)
    return round(math.atan2(-dx, -dz), 5)


def build_first_person_route_plan(
    campus_map: CampusMap,
    active_route: Optional[Dict[str, Any]],
    floor_elevations: Optional[Dict[int, float]] = None,
    auto_enter_fpp: bool = False,
    initial_camera_mode: str = "overview",
    walkthrough_state: str = "READY_TO_WALK",
    position_mode: str = "SIMULATED_WALKTHROUGH",
    reduced_motion: bool = False,
) -> Dict[str, Any]:
    """Assemble collision-safe FPP trajectory points aligned to doors, ramps, and floors."""
    elev_map = floor_elevations or {-1: 0.0, 0: 0.5, 1: 6.5, 2: 12.5, 3: 18.5, 4: 24.5}
    base_plan: Dict[str, Any] = {
        "enabled": False,
        "auto_enter_fpp": bool(auto_enter_fpp),
        "initial_camera_mode": str(initial_camera_mode or "overview"),
        "walkthrough_state": str(walkthrough_state or "READY_TO_WALK"),
        "position_mode": str(position_mode or "SIMULATED_WALKTHROUGH"),
        "eye_height_m": DEFAULT_EYE_HEIGHT_M,
        "fov_deg": DEFAULT_FPP_FOV_DEG,
        "walk_speed_mps": DEFAULT_WALK_SPEED_MPS,
        "reduced_motion": bool(reduced_motion),
        "destination_name": "",
        "destination_id": None,
        "is_exterior_only_dest": False,
        "contains_unverified_segments": False,
        "track_points": [],
        "steps": [],
        "total_track_distance_m": 0.0,
    }

    if not active_route or not active_route.get("success"):
        return base_plan

    path_ids: List[str] = list(active_route.get("path") or [])
    if len(path_ids) < 2:
        return base_plan

    guidance_steps = build_phase19_guidance(path_ids, campus_map)
    steps_meta = active_route.get("steps") or []
    dest_id = path_ids[-1]
    dest_loc = campus_map.get_location(dest_id) or {}
    dest_bld_id = str(dest_loc.get("building_id") or "")
    is_exterior_only = dest_bld_id in EXTERIOR_ONLY_BUILDINGS or dest_id in (
        "OUT_HOSTEL_BLOCKS",
        "OUT_COLOSSEUM",
        "OUT_CRICKET",
        "OUT_AQUATICS",
        "OUT_ADMIN_BLOCK",
        "OUT_EAST_ACADEMIC",
        "OUT_AEROSPACE",
        "OUT_HOSTEL_NORTH",
        "OUT_WEST_SUBSTATION",
        "OUT_PARKING_ACC",
        "OUT_PLAYGROUND",
    )

    contains_unverified = any(nid in UNVERIFIED_AUDIT_NODES for nid in path_ids)
    waypoints: List[Dict[str, Any]] = list(active_route.get("waypoints") or [])
    if len(waypoints) != len(path_ids):
        return base_plan

    track_points: List[Dict[str, Any]] = []

    def _push_pt(
        x: float,
        y: float,
        z: float,
        fl: int,
        seg_kind: str,
        step_idx: int,
        node_id: Optional[str] = None,
        zone_tag: str = "",
        open_doors: bool = False,
        canteen_interior: bool = False,
    ) -> None:
        if track_points:
            last = track_points[-1]
            if (
                abs(last["x"] - x) < 0.05
                and abs(last["y"] - y) < 0.05
                and abs(last["z"] - z) < 0.05
            ):
                return
        track_points.append({
            "x": round(float(x), 3),
            "y": round(float(y), 3),
            "z": round(float(z), 3),
            "floor": int(fl),
            "segment_kind": seg_kind,
            "step_index": int(step_idx),
            "node_id": node_id,
            "zone_tag": zone_tag,
            "open_doors": bool(open_doors),
            "canteen_interior": bool(canteen_interior),
        })

    for i in range(len(waypoints)):
        wp = waypoints[i]
        nid = str(wp["id"])
        fl = int(wp.get("floor", -1))
        wx = float(wp["x"])
        wy = float(elev_map.get(fl, 0.0)) + (0.48 if fl >= 0 else 0.06)
        wz = float(wp["z"])
        step_idx = min(i, max(0, len(guidance_steps) - 1))

        if i == 0:
            _push_pt(wx, wy, wz, fl, "start", step_idx, node_id=nid)
            continue

        prev_wp = waypoints[i - 1]
        prev_id = str(prev_wp["id"])
        prev_fl = int(prev_wp.get("floor", -1))
        step_raw = steps_meta[i - 1] if (i - 1) < len(steps_meta) else {}
        prev_step_raw = steps_meta[i - 2] if (i - 2) >= 0 and (i - 2) < len(steps_meta) else {}
        next_step_raw = steps_meta[i] if i < len(steps_meta) else {}

        is_elev = bool(step_raw.get("has_elevator", False))
        prev_was_elev = bool(prev_step_raw.get("has_elevator", False))
        next_is_elev = bool(next_step_raw.get("has_elevator", False))
        is_stairs = bool(step_raw.get("has_stairs", False))
        is_ramp = bool(step_raw.get("has_ramp", False))

        # Threshold alignments prevent wall clipping when entering FET or Canteen
        is_dest_step = (i == len(waypoints) - 1)
        if nid == "OUT_DINING_COMPLEX" and prev_id != "OUT_DINING_COMPLEX":
            if is_dest_step:
                # Guide cleanly onto Canteen South Plaza + Double Glazed Doors -> Central Customer Dining Zone (~7m before Counter)
                _push_pt(65.0, elev_map[-1] + 0.14, 35.4, -1, "canteen_approach", i - 1, zone_tag="CANTEEN_PLAZA", open_doors=True)
                _push_pt(65.0, elev_map[-1] + 0.34, 30.8, -1, "canteen_entrance", i - 1, zone_tag="CANTEEN_DOORS", open_doors=True, canteen_interior=True)
                _push_pt(65.0, elev_map[-1] + 0.34, 24.8, -1, "canteen_interior", i - 1, node_id=nid, zone_tag="CANTEEN_AISLE", open_doors=True, canteen_interior=True)
                _push_pt(65.0, elev_map[-1] + 0.34, 22.8, -1, "canteen_interior", i - 1, node_id=nid, zone_tag="CANTEEN_COUNTER_VIEW", open_doors=True, canteen_interior=True)
            else:
                # Pass outside along the southern Canteen colonnade plaza without entering dining hall
                _push_pt(65.0, elev_map[-1] + 0.14, 35.4, -1, "walk", i - 1, node_id=nid, zone_tag="CANTEEN_PLAZA_BYPASS")
            continue

        if prev_id == "OUT_DINING_COMPLEX" and nid != "OUT_DINING_COMPLEX" and i == 1:
            _push_pt(65.0, elev_map[-1] + 0.34, 30.8, -1, "exit_building", i - 1, zone_tag="CANTEEN_DOORS", open_doors=True, canteen_interior=True)
            _push_pt(65.0, elev_map[-1] + 0.14, 35.4, -1, "canteen_exit", i - 1, zone_tag="CANTEEN_PLAZA", open_doors=True)

        if nid == "FET_G_ENTRANCE_FOYER" and prev_fl == -1:
            if prev_id == "OUT_FET_FRONT_PORTICO":
                _push_pt(0.0, elev_map[-1] + 0.45, 42.5, -1, "enter_building", i - 1, zone_tag="FET_PORTICO", open_doors=True)
                _push_pt(0.0, elev_map[0] + 0.48, 33.4, 0, "enter_building", i - 1, zone_tag="FET_DOOR_THRESHOLD", open_doors=True)
                _push_pt(0.0, elev_map[0] + 0.48, 22.4, 0, "enter_building", i - 1, zone_tag="FET_FOYER_CORRIDOR", open_doors=True)
            elif prev_id == "OUT_FET_WEST_RAMP":
                _push_pt(-18.0, elev_map[-1] + 0.45, 22.0, -1, "ramp", i - 1, zone_tag="FET_WEST_RAMP", open_doors=True)
                _push_pt(-16.0, elev_map[0] + 0.48, 22.0, 0, "enter_building", i - 1, zone_tag="FET_WEST_ENTRY", open_doors=True)

        if prev_id == "FET_G_ENTRANCE_FOYER" and fl == -1:
            if nid == "OUT_FET_FRONT_PORTICO":
                _push_pt(0.0, elev_map[0] + 0.48, 22.4, 0, "exit_building", i - 1, zone_tag="FET_FOYER_CORRIDOR", open_doors=True)
                _push_pt(0.0, elev_map[0] + 0.48, 33.4, 0, "exit_building", i - 1, zone_tag="FET_DOOR_THRESHOLD", open_doors=True)
                _push_pt(0.0, elev_map[-1] + 0.45, 42.5, -1, "exit_building", i - 1, zone_tag="FET_PORTICO", open_doors=True)

        if prev_id == "OUT_FET_WEST_RAMP" and nid == "FET_0F_ELEVATOR":
            _push_pt(-18.0, elev_map[0] + 0.48, 22.2, 0, "ramp", i - 1, zone_tag="FET_WEST_RAMP_TOP", open_doors=True)

        # If exiting an elevator vertical sequence onto floor corridor, step out South (+Z) through open doors first
        if prev_was_elev and not is_elev and "ELEVATOR" in prev_id:
            fl_exit = prev_fl
            y_exit = float(elev_map.get(fl_exit, 0.0)) + 0.48
            _push_pt(-6.0, y_exit, 18.02, fl_exit, "elev_arrive_open", max(0, i - 2), zone_tag=f"ELEV_ARRIVED_OPEN:{fl_exit}")
            _push_pt(-6.0, y_exit, 19.82, fl_exit, "elev_exit", i - 1, zone_tag=f"ELEV_EXIT_DOORS:{fl_exit}")
            _push_pt(-6.0, y_exit, 22.2, fl_exit, "walk", i - 1, zone_tag=f"ELEV_CORRIDOR_EXIT:{fl_exit}")

        # Keep indoor FET corridor chords safely along the annular corridor (r ~ 22.2m), clear of the open central atrium
        if fl >= 0 and fl == prev_fl and track_points and not is_elev and "ELEVATOR" not in nid:
            last_pt = track_points[-1]
            mx = 0.5 * (last_pt["x"] + wx)
            mz = 0.5 * (last_pt["z"] + wz)
            mid_r = math.hypot(mx, mz)
            if mid_r < 20.4 and mid_r > 0.2:
                arc_r = 22.2
                _push_pt(mx * (arc_r / mid_r), wy, mz * (arc_r / mid_r), fl, "walk", min(i - 1, max(0, len(guidance_steps) - 1)), zone_tag="FET_CORRIDOR_ARC")

        # Approaching elevator from corridor before boarding vertical ride
        if "ELEVATOR" in nid and not is_elev and next_is_elev:
            _push_pt(-6.0, wy, 22.2, fl, "elev_approach", i - 1, zone_tag="ELEV_LOBBY_APPROACH")
            _push_pt(-6.0, wy, 19.82, fl, "elev_enter", i - 1, zone_tag="ELEV_DOORS_ENTER")
            _push_pt(-6.0, wy, 17.85, fl, "elev_cabin_board", i - 1, node_id=nid, zone_tag=f"ELEV_CABIN_READY:{fl}")
            continue

        # Vertical elevator ride between floors (aligned inside illuminated cab at x=-6, z=17.85)
        if is_elev and "ELEVATOR" in nid:
            _push_pt(-6.0, wy, 17.85, fl, "elevator", min(i - 1, max(0, len(guidance_steps) - 1)), node_id=nid, zone_tag=f"ELEV_RIDE:{prev_fl}->{fl}")
            if is_dest_step:
                _push_pt(-6.0, wy, 19.82, fl, "elev_exit", i - 1, zone_tag=f"ELEV_EXIT_DOORS:{fl}")
                _push_pt(-6.0, wy, 22.2, fl, "arrive", i - 1, node_id=nid, zone_tag=f"ELEV_CORRIDOR_EXIT:{fl}")
            continue

        seg_kind = (
            "elevator"
            if is_elev
            else ("stairs" if is_stairs else ("ramp" if is_ramp else ("arrive" if i == len(waypoints) - 1 else "walk")))
        )
        zone = f"EXTERIOR_APPROACH_ONLY:{nid}" if (is_exterior_only and i == len(waypoints) - 1) else ""
        _push_pt(wx, wy, wz, fl, seg_kind, min(i - 1, max(0, len(guidance_steps) - 1)), node_id=nid, zone_tag=zone)

    # Compute cumulative metric distances along refined FPP track
    cum_dist = 0.0
    for idx, pt in enumerate(track_points):
        if idx > 0:
            p0 = track_points[idx - 1]
            d_seg = math.sqrt((pt["x"] - p0["x"]) ** 2 + (pt["y"] - p0["y"]) ** 2 + (pt["z"] - p0["z"]) ** 2)
            cum_dist += d_seg
        pt["cum_dist_m"] = round(cum_dist, 3)

    step_payload = [s.to_dict() for s in guidance_steps]

    base_plan.update({
        "enabled": True,
        "destination_name": str(dest_loc.get("name") or dest_id),
        "destination_id": dest_id,
        "is_exterior_only_dest": bool(is_exterior_only),
        "contains_unverified_segments": bool(contains_unverified),
        "track_points": track_points,
        "steps": step_payload,
        "total_track_distance_m": round(cum_dist, 1),
    })
    return base_plan


def get_first_person_hud_css() -> str:
    """Return CSS styles for the non-obstructive First-Person 3D Navigation HUD and mobile pad."""
    return """
    #fpp-nav-hud {
      position: absolute;
      inset: 0;
      box-sizing: border-box;
      pointer-events: none;
      z-index: 22;
      display: none;
      flex-direction: column;
      justify-content: flex-start;
      gap: 6px;
      padding: 78px 14px 12px 14px;
    }
    #fpp-nav-hud.visible {
      display: flex;
    }
    .fpp-top-stack {
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 6px;
      width: 100%;
    }
    .fpp-hud-top {
      align-self: center;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: center;
      gap: 8px;
      background: rgba(7, 19, 15, 0.88);
      border: 1px solid rgba(53, 217, 154, 0.42);
      border-radius: 10px;
      padding: 5px 12px;
      backdrop-filter: blur(10px);
      box-shadow: 0 6px 20px rgba(0, 0, 0, 0.45);
      pointer-events: auto;
      max-width: 96%;
    }
    .fpp-dest-label {
      font-size: 12px;
      font-weight: 800;
      color: #F8FAFC;
      letter-spacing: 0.35px;
    }
    .fpp-badge {
      font-size: 10px;
      font-weight: 800;
      padding: 2px 8px;
      border-radius: 999px;
      background: rgba(16, 185, 129, 0.22);
      color: #35D99A;
      border: 1px solid #35D99A;
      text-transform: uppercase;
      white-space: nowrap;
    }
    .fpp-badge.ready { background: rgba(56, 189, 248, 0.22); color: #7DD3FC; border-color: #38BDF8; }
    .fpp-badge.paused { background: rgba(245, 185, 66, 0.22); color: #FDE68A; border-color: #F5B942; }
    .fpp-badge.arrived { background: rgba(16, 185, 129, 0.32); color: #A7F3D0; border-color: #10B981; }
    .fpp-badge.sim { background: rgba(168, 85, 247, 0.22); color: #E9D5FF; border-color: #C084FC; }
    .fpp-badge.warn { background: rgba(245, 158, 11, 0.22); color: #FDE68A; border-color: #F59E0B; }
    .fpp-dist-top {
      font-size: 11.5px;
      font-weight: 700;
      color: #A7F3D0;
    }
    .fpp-hud-center {
      align-self: center;
      background: rgba(7, 19, 15, 0.80);
      border: 1px solid rgba(53, 217, 154, 0.35);
      border-radius: 12px;
      padding: 8px 14px;
      display: flex;
      align-items: center;
      gap: 10px;
      max-width: min(560px, 92%);
      backdrop-filter: blur(8px);
      box-shadow: 0 6px 24px rgba(0, 0, 0, 0.38);
      pointer-events: none;
    }
    .fpp-dir-icon {
      font-size: 22px;
      line-height: 1;
      flex-shrink: 0;
    }
    .fpp-turn-title {
      font-size: 12.5px;
      font-weight: 700;
      color: #F8FAFC;
      line-height: 1.3;
    }
    .fpp-turn-sub {
      font-size: 10.5px;
      color: #A7F3D0;
      margin-top: 2px;
    }
    .fpp-progress-row {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-top: 5px;
    }
    .fpp-progress-track {
      flex: 1;
      height: 5px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.14);
      overflow: hidden;
    }
    .fpp-progress-fill {
      height: 100%;
      width: 0%;
      background: linear-gradient(90deg, #10B981, #35D99A);
      transition: width 0.25s ease;
    }
    .fpp-progress-pct {
      font-size: 10px;
      font-weight: 800;
      color: #35D99A;
      min-width: 28px;
      text-align: right;
    }
    .fpp-collision-cue {
      align-self: center;
      margin-top: auto;
      margin-bottom: 6px;
      background: rgba(120, 53, 15, 0.90);
      border: 1px solid #F59E0B;
      color: #FDE68A;
      border-radius: 999px;
      padding: 4px 12px;
      font-size: 11px;
      font-weight: 700;
      opacity: 0;
      transition: opacity 0.2s ease;
      pointer-events: none;
    }
    .fpp-collision-cue.visible {
      opacity: 1;
    }
    .fpp-hud-bottom-wrap {
      display: flex;
      align-items: flex-end;
      justify-content: space-between;
      gap: 10px;
      width: 100%;
    }
    .fpp-hud-bottom {
      flex: 1;
      background: rgba(7, 19, 15, 0.90);
      border: 1px solid rgba(53, 217, 154, 0.38);
      border-radius: 12px;
      padding: 8px 12px;
      backdrop-filter: blur(10px);
      box-shadow: 0 8px 26px rgba(0, 0, 0, 0.52);
      pointer-events: auto;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }
    .fpp-telemetry-strip {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      font-size: 11px;
      color: #CBD5E1;
      font-weight: 600;
    }
    .fpp-telemetry-strip b { color: #35D99A; }
    .fpp-ctrl-row {
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
      align-items: center;
    }
    .fpp-btn {
      background: rgba(22, 163, 106, 0.22);
      border: 1px solid rgba(53, 217, 154, 0.42);
      color: #F8FAFC;
      border-radius: 7px;
      padding: 5px 9px;
      font-size: 11px;
      font-weight: 700;
      cursor: pointer;
      min-height: 29px;
      white-space: nowrap;
    }
    .fpp-btn:hover { background: rgba(53, 217, 154, 0.38); }
    .fpp-btn.primary { background: #16A36A; border-color: #35D99A; color: #FFFFFF; }
    .fpp-btn.danger { background: rgba(185, 28, 28, 0.28); border-color: #F87171; color: #FCA5A5; }
    .fpp-btn.active { background: #0284C7; border-color: #38BDF8; color: #FFFFFF; }
    .fpp-touch-pad {
      display: none;
      grid-template-columns: repeat(3, 38px);
      grid-template-rows: repeat(2, 36px);
      gap: 4px;
      background: rgba(7, 19, 15, 0.88);
      border: 1px solid rgba(53, 217, 154, 0.35);
      border-radius: 10px;
      padding: 6px;
      pointer-events: auto;
      flex-shrink: 0;
    }
    .fpp-touch-pad button {
      background: rgba(22, 163, 106, 0.26);
      border: 1px solid rgba(53, 217, 154, 0.45);
      color: #F8FAFC;
      border-radius: 6px;
      font-size: 13px;
      font-weight: 800;
      cursor: pointer;
    }
    .fpp-arrival-banner {
      display: none;
      align-self: center;
      background: rgba(6, 78, 59, 0.94);
      border: 2px solid #35D99A;
      border-radius: 14px;
      padding: 12px 18px;
      text-align: center;
      pointer-events: auto;
      box-shadow: 0 10px 30px rgba(0, 0, 0, 0.6);
    }
    .fpp-arrival-banner.visible { display: block; }
    @media (max-width: 768px) {
      #fpp-nav-hud { padding: 12px 8px 8px 8px; gap: 5px; }
      .fpp-touch-pad {
        display: grid;
        grid-template-columns: repeat(3, 40px);
        grid-template-rows: repeat(2, 38px);
        gap: 4px;
        padding: 5px;
      }
      .fpp-touch-pad button { font-size: 14px; }
      .fpp-hud-top { padding: 5px 8px; gap: 4px; }
      .fpp-dest-label { font-size: 10.5px; }
      .fpp-hud-center { padding: 6px 10px; max-width: 97%; }
      .fpp-turn-title { font-size: 11px; }
      .fpp-hud-bottom { padding: 6px 8px; gap: 5px; }
      .fpp-btn { padding: 4px 6px; font-size: 10px; min-height: 28px; }
    }
    """


def get_first_person_hud_html() -> str:
    """Return non-obstructive First-Person 3D Navigation overlay HUD DOM markup."""
    return """
    <div id="fpp-nav-hud">
      <div class="fpp-top-stack">
        <div class="fpp-hud-top">
          <span class="fpp-dest-label" id="fpp-dest-name">DESTINATION: CAMPUS</span>
          <span class="fpp-badge ready" id="fpp-walk-state">READY TO WALK</span>
          <span class="fpp-badge" id="fpp-area-name" style="background:rgba(15,118,110,0.28); color:#5EEAD4; border-color:#14B8A6;">OUTDOOR CAMPUS</span>
          <span class="fpp-badge" id="fpp-cam-readout" style="background:rgba(2,132,199,0.24); color:#7DD3FC; border-color:#38BDF8;">1ST PERSON</span>
          <span class="fpp-badge sim" id="fpp-pos-mode">SIMULATED WALKTHROUGH — NOT LIVE POSITIONING</span>
          <span class="fpp-badge warn" id="fpp-ext-badge" style="display:none;">EXTERIOR APPROACH ONLY</span>
          <span class="fpp-dist-top" id="fpp-dist-top">0 m remaining</span>
        </div>

        <div class="fpp-hud-center" id="fpp-center-cue">
          <span class="fpp-dir-icon" id="fpp-dir-icon">🚶</span>
          <div style="flex:1; min-width:0;">
            <div class="fpp-turn-title" id="fpp-turn-title">Ready at starting position. Press Start Walking to begin.</div>
            <div class="fpp-turn-sub" id="fpp-turn-sub">WASD / Arrows explore · Space Pause · ESC Exit</div>
            <div class="fpp-progress-row">
              <div class="fpp-progress-track"><div class="fpp-progress-fill" id="fpp-progress-fill"></div></div>
              <span class="fpp-progress-pct" id="fpp-progress-pct">0%</span>
            </div>
          </div>
        </div>
      </div>

      <div class="fpp-arrival-banner" id="fpp-arrival-banner">
        <div style="font-size:15px; font-weight:800; color:#35D99A; margin-bottom:4px;">🎯 YOU HAVE ARRIVED</div>
        <div style="font-size:12px; color:#F8FAFC; margin-bottom:8px;" id="fpp-arrival-dest">Arrived at Destination</div>
        <button class="fpp-btn primary" id="fpp-btn-arrival-overview" type="button">🗺️ Return to Campus Overview</button>
      </div>

      <div class="fpp-collision-cue" id="fpp-collision-cue">🚧 Wall / obstacle clearance maintained</div>

      <div class="fpp-hud-bottom-wrap">
        <div class="fpp-hud-bottom">
          <div class="fpp-telemetry-strip">
            <span id="fpp-speed-readout">Sim Speed: <b>1.4 m/s (1x)</b></span>
            <span>Remaining: <b id="fpp-rem-dist">0 m</b></span>
            <span>ETA: <b id="fpp-eta">0 s</b></span>
            <span id="fpp-floor-readout">Level: <b>Outdoor</b></span>
          </div>
          <div class="fpp-ctrl-row">
            <button class="fpp-btn primary" id="fpp-btn-walk" type="button">🚶 Start Walking</button>
            <button class="fpp-btn" id="fpp-btn-pause" type="button" style="display:none;">⏸️ Pause</button>
            <button class="fpp-btn primary" id="fpp-btn-resume" type="button" style="display:none;">▶️ Resume</button>
            <button class="fpp-btn" id="fpp-btn-speed" type="button" title="Walk Speed Multiplier">1x</button>
            <button class="fpp-btn" id="fpp-btn-recalc" type="button" title="Recalculate Active Route">🔄 Recalculate</button>
            <button class="fpp-btn active" id="fpp-mode-fpp" type="button">👁️ 1st Person</button>
            <button class="fpp-btn" id="fpp-mode-tpp" type="button">🧍 3rd Person</button>
            <button class="fpp-btn" id="fpp-mode-route" type="button">🧭 Follow Route</button>
            <button class="fpp-btn" id="fpp-mode-free" type="button">🖐️ Free Cam</button>
            <button class="fpp-btn" id="fpp-btn-overview" type="button">🏛️ Overview</button>
            <button class="fpp-btn danger" id="fpp-btn-end" type="button">⏹️ End</button>
          </div>
        </div>
        <div class="fpp-touch-pad" aria-label="First-person touch controls">
          <div></div>
          <button id="fpp-touch-fwd" type="button" aria-label="Step Forward" title="Step Forward">▲</button>
          <div></div>
          <button id="fpp-touch-left" type="button" aria-label="Turn Left" title="Turn Left">◀</button>
          <button id="fpp-touch-back" type="button" aria-label="Step Backward" title="Step Back">▼</button>
          <button id="fpp-touch-right" type="button" aria-label="Turn Right" title="Turn Right">▶</button>
        </div>
      </div>
    </div>
    """


def get_first_person_threejs_code() -> str:
    """Return modular Three.js First-Person Camera, Human Navigator Rig & Walkthrough logic."""
    return r"""
      // =========================================================================
      // FIRST-PERSON 3D CAMPUS NAVIGATION, HUMAN RIG & CAMERA CONTROLLER
      // =========================================================================
      const fppData = DATA.first_person_navigation || {};
      const fppTrackRaw = Array.isArray(fppData.track_points) && fppData.track_points.length > 1
        ? fppData.track_points
        : ((DATA.active_route && Array.isArray(DATA.active_route.waypoints) && DATA.active_route.waypoints.length > 1)
            ? DATA.active_route.waypoints.map((w, idx) => ({
                x: w.x, y: w.y - 0.25, z: w.z, floor: w.floor,
                segment_kind: idx === 0 ? 'start' : 'walk', step_index: Math.max(0, idx - 1),
                node_id: w.id, zone_tag: '', open_doors: false, canteen_interior: false
              }))
            : []);

      const fppHud = document.getElementById('fpp-nav-hud');
      const fppDestEl = document.getElementById('fpp-dest-name');
      const fppWalkStateEl = document.getElementById('fpp-walk-state');
      const fppAreaNameEl = document.getElementById('fpp-area-name');
      const fppCamReadoutEl = document.getElementById('fpp-cam-readout');
      const fppPosModeEl = document.getElementById('fpp-pos-mode');
      const fppExtBadge = document.getElementById('fpp-ext-badge');
      const fppDistTopEl = document.getElementById('fpp-dist-top');
      const fppDirIconEl = document.getElementById('fpp-dir-icon');
      const fppTurnTitleEl = document.getElementById('fpp-turn-title');
      const fppTurnSubEl = document.getElementById('fpp-turn-sub');
      const fppProgressFill = document.getElementById('fpp-progress-fill');
      const fppProgressPct = document.getElementById('fpp-progress-pct');
      const fppCollisionCue = document.getElementById('fpp-collision-cue');
      const fppArrivalBanner = document.getElementById('fpp-arrival-banner');
      const fppArrivalDest = document.getElementById('fpp-arrival-dest');
      const fppSpeedReadout = document.getElementById('fpp-speed-readout');
      const fppRemDistEl = document.getElementById('fpp-rem-dist');
      const fppEtaEl = document.getElementById('fpp-eta');
      const fppFloorReadout = document.getElementById('fpp-floor-readout');

      const btnFppWalk = document.getElementById('fpp-btn-walk');
      const btnFppPause = document.getElementById('fpp-btn-pause');
      const btnFppResume = document.getElementById('fpp-btn-resume');
      const btnFppSpeed = document.getElementById('fpp-btn-speed');
      const btnFppRecalc = document.getElementById('fpp-btn-recalc');
      const btnFppEnd = document.getElementById('fpp-btn-end');
      const btnFppOverview = document.getElementById('fpp-btn-overview');
      const btnFppArrivalOverview = document.getElementById('fpp-btn-arrival-overview');

      const btnModeFpp = document.getElementById('fpp-mode-fpp');
      const btnModeTpp = document.getElementById('fpp-mode-tpp');
      const btnModeRoute = document.getElementById('fpp-mode-route');
      const btnModeFree = document.getElementById('fpp-mode-free');

      // Also link Top HUD camera buttons
      const topBtnCamFpp = document.getElementById('btn-cam-fpp');
      const topBtnCamTpp = document.getElementById('btn-cam-tpp');

      // 1. Reusable Procedural Human Navigator Model (~1.72 m tall)
      function createHumanNavigatorModel() {
        const navRoot = new THREE.Group();
        const shadowDisc = new THREE.Mesh(
          new THREE.CircleGeometry(0.58, 24),
          new THREE.MeshBasicMaterial({ color: 0x020617, transparent: true, opacity: 0.48, depthWrite: false })
        );
        shadowDisc.rotation.x = -Math.PI / 2;
        shadowDisc.position.y = 0.04;
        navRoot.add(shadowDisc);

        const bodyGroup = new THREE.Group();
        const jacketMat = new THREE.MeshStandardMaterial({ color: 0x16A36A, roughness: 0.55, metalness: 0.12 });
        const pantsMat = new THREE.MeshStandardMaterial({ color: 0x1E293B, roughness: 0.72 });
        const skinMat = new THREE.MeshStandardMaterial({ color: 0xE2A87E, roughness: 0.6 });
        const hairMat = new THREE.MeshStandardMaterial({ color: 0x0F172A, roughness: 0.85 });
        const shoeMat = new THREE.MeshStandardMaterial({ color: 0x0B0F14, roughness: 0.75 });
        const accentMat = new THREE.MeshStandardMaterial({ color: 0x38BDF8, emissive: 0x0284C7, emissiveIntensity: 0.35 });

        // Left & Right Articulated Legs
        function makeLeg(offsetX) {
          const hipPivot = new THREE.Group();
          hipPivot.position.set(offsetX, 0.84, 0);
          const legMesh = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.76, 0.20), pantsMat);
          legMesh.position.y = -0.38;
          legMesh.castShadow = true;
          const shoeMesh = new THREE.Mesh(new THREE.BoxGeometry(0.19, 0.10, 0.30), shoeMat);
          shoeMesh.position.set(0, -0.78, -0.04);
          hipPivot.add(legMesh, shoeMesh);
          return hipPivot;
        }
        const leftLegPivot = makeLeg(-0.14);
        const rightLegPivot = makeLeg(0.14);
        bodyGroup.add(leftLegPivot, rightLegPivot);

        // Torso & Backpack Accent
        const torso = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.58, 0.24), jacketMat);
        torso.position.set(0, 1.15, 0);
        torso.castShadow = true;
        bodyGroup.add(torso);

        const pack = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.38, 0.12), accentMat);
        pack.position.set(0, 1.18, 0.17);
        bodyGroup.add(pack);

        // Left & Right Articulated Arms
        function makeArm(offsetX) {
          const shoulderPivot = new THREE.Group();
          shoulderPivot.position.set(offsetX, 1.38, 0);
          const armMesh = new THREE.Mesh(new THREE.BoxGeometry(0.13, 0.52, 0.14), jacketMat);
          armMesh.position.y = -0.24;
          const handMesh = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.12, 0.11), skinMat);
          handMesh.position.y = -0.52;
          shoulderPivot.add(armMesh, handMesh);
          return shoulderPivot;
        }
        const leftArmPivot = makeArm(-0.32);
        const rightArmPivot = makeArm(0.32);
        bodyGroup.add(leftArmPivot, rightArmPivot);

        // Head & Forward Direction Visor (-Z is forward)
        const head = new THREE.Mesh(new THREE.SphereGeometry(0.165, 16, 14), skinMat);
        head.position.set(0, 1.61, 0);
        head.castShadow = true;
        const hairCap = new THREE.Mesh(new THREE.SphereGeometry(0.172, 14, 10, 0, Math.PI * 2, 0, Math.PI * 0.55), hairMat);
        hairCap.position.set(0, 1.62, 0);
        const visorBand = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.06, 0.08), accentMat);
        visorBand.position.set(0, 1.63, -0.14);
        bodyGroup.add(head, hairCap, visorBand);

        navRoot.add(bodyGroup);

        // Subtle Non-Intrusive First-Person Hands (visible only in bottom corners during FPP walking)
        const fpHandsGroup = new THREE.Group();
        const fpLeftHand = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.09, 0.18), jacketMat);
        fpLeftHand.position.set(-0.28, -0.30, -0.34);
        const fpRightHand = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.09, 0.18), jacketMat);
        fpRightHand.position.set(0.28, -0.30, -0.34);
        fpHandsGroup.add(fpLeftHand, fpRightHand);
        fpHandsGroup.visible = false;

        return {
          root: navRoot,
          bodyGroup,
          shadowDisc,
          leftLegPivot,
          rightLegPivot,
          leftArmPivot,
          rightArmPivot,
          fpHandsGroup,
          fpLeftHand,
          fpRightHand
        };
      }

      const navigatorRig = createHumanNavigatorModel();
      navigatorRig.root.visible = false;
      scene.add(navigatorRig.root);

      // Attach camera-local hands to camera when in scene
      camera.add(navigatorRig.fpHandsGroup);
      if (!scene.children.includes(camera)) {
        scene.add(camera);
      }

      // 2. State Variables, Arc-Length Parameterization & Collision Hulls
      const fppState = {
        mode: 'overview', // 'first_person' | 'third_person' | 'follow_route' | 'free_camera' | 'overview'
        walkState: fppData.walkthrough_state || 'READY_TO_WALK', // 'READY_TO_WALK' | 'WALKING' | 'PAUSED' | 'ARRIVED' | 'ENDED'
        positionMode: fppData.position_mode || 'SIMULATED_WALKTHROUGH',
        eyeHeightM: Number(fppData.eye_height_m || 1.68),
        fppFov: Number(fppData.fov_deg || 75),
        defaultFov: 45,
        walkSpeedBase: Number(fppData.walk_speed_mps || 1.38),
        currentSpeedMps: 0.0,
        accelRate: 4.5,
        decelRate: 6.5,
        headBobAmp: 0.018,
        speedMultIdx: 1,
        speedMultipliers: [0.5, 1.0, 2.0, 4.0],
        distTraveledM: 0.0,
        totalDistM: 0.0,
        pos: new THREE.Vector3(20, 0.06, 140),
        floor: -1,
        yaw: 0.0,
        pitch: -0.025,
        userLookYawOffset: 0.0,
        userLookPitchOffset: 0.0,
        walkCyclePhase: 0.0,
        canteenFppActive: false,
        keysDown: {},
        liveAnchored: false,
        manualPosOverride: false,
        frameTick: 0,
        elevDwellTimer: 0.0,
        elevDoneSegKey: '',
        collisionBannerUntil: 0.0,
        lastCollisionReason: '',
        lastBlocked: false,
        areaName: 'Campus Grounds',
      };

      // Build deterministic spatial collision bounds from real 3D architectural geometry
      const COLLISION_BOXES = [];
      (function initCollisionBoxes() {
        const blds = (DATA && DATA.buildings) ? DATA.buildings : [];
        blds.forEach(b => {
          const bid = b.id;
          if (bid === 'BLD_FET' || bid === 'BLD_DINING' || bid === 'BLD_CRICKET') return;
          const cx = Number(b.center_x || 0), cz = Number(b.center_z || 0);
          const hw = Number(b.width || 24) * 0.5 + 0.65;
          const hd = Number(b.depth || 20) * 0.5 + 0.65;
          COLLISION_BOXES.push({ floor: -1, minX: cx - hw, maxX: cx + hw, minZ: cz - hd, maxZ: cz + hd, tag: 'Building Perimeter: ' + (b.short_label || b.name || bid) });
        });

        // Canteen (BLD_DINING at 65, 20; 36x22) exterior perimeter walls leaving South Double Glazed Doors open (63.4..66.6)
        COLLISION_BOXES.push({ floor: -1, minX: 46.6, maxX: 63.3, minZ: 30.1, maxZ: 31.6, tag: 'Canteen South Wall' });
        COLLISION_BOXES.push({ floor: -1, minX: 66.7, maxX: 83.4, minZ: 30.1, maxZ: 31.6, tag: 'Canteen South Wall' });
        COLLISION_BOXES.push({ floor: -1, minX: 46.6, maxX: 83.4, minZ: 8.6, maxZ: 10.2, tag: 'Canteen North Wall' });
        COLLISION_BOXES.push({ floor: -1, minX: 46.6, maxX: 48.0, minZ: 8.6, maxZ: 31.6, tag: 'Canteen West Wall' });
        COLLISION_BOXES.push({ floor: -1, minX: 82.0, maxX: 83.4, minZ: 8.6, maxZ: 31.6, tag: 'Canteen East Wall' });

        // Canteen Food Serving Counter & Prep Kitchen Bays
        COLLISION_BOXES.push({ floor: -1, minX: 54.6, maxX: 75.4, minZ: 13.0, maxZ: 15.2, tag: 'Food Serving Counter' });
        COLLISION_BOXES.push({ floor: -1, minX: 50.6, maxX: 76.6, minZ: 9.8, maxZ: 12.1, tag: 'Kitchen Prep Bay' });

        // Canteen Dining Tables & Chairs (mapped accurately to ARCH_SPEC.canteen.dining_tables)
        const tables = (DATA && DATA.architecture && DATA.architecture.canteen && DATA.architecture.canteen.dining_tables)
          ? DATA.architecture.canteen.dining_tables
          : [];
        tables.forEach(tb => {
          const wx = 65.0 + Number(tb.x || 0);
          const wz = 20.0 + Number(tb.z || 0);
          COLLISION_BOXES.push({ floor: -1, minX: wx - 1.45, maxX: wx + 1.45, minZ: wz - 1.35, maxZ: wz + 1.35, tag: 'Dining Table & Chairs' });
        });
      })();

      function isBlockedAtXZ(nx, nz, floorIdx) {
        if (nx < -92.0 || nx > 162.0 || nz < -142.0 || nz > 145.0) {
          return { blocked: true, reason: 'Campus Perimeter Boundary' };
        }
        if (floorIdx < 0) {
          // Check FET Building footprint outdoors except Entrance Portico & West Ramp threshold
          const rFet = Math.hypot(nx, nz);
          const inSouthPortico = (Math.abs(nx) < 8.5 && nz >= 32.0 && nz <= 44.5);
          const inWestRamp = (nx >= -23.5 && nx <= -14.5 && nz >= 18.0 && nz <= 34.0);
          if (rFet < 38.6 && !inSouthPortico && !inWestRamp) {
            return { blocked: true, reason: 'FET Exterior Facade Wall' };
          }
          // Block outdoor South Canteen Door leaf zone only if closed
          if (typeof targetDoorsOpen === 'number' && targetDoorsOpen < 0.4 && Math.abs(nx - 65.0) < 2.2 && nz >= 29.8 && nz <= 31.8) {
            return { blocked: true, reason: 'Canteen Entrance Doors Closed' };
          }
          for (let i = 0; i < COLLISION_BOXES.length; i++) {
            const b = COLLISION_BOXES[i];
            if (nx >= b.minX && nx <= b.maxX && nz >= b.minZ && nz <= b.maxZ) {
              return { blocked: true, reason: b.tag };
            }
          }
        } else {
          // Indoor FET Floor (0F-4F): keep inside annular corridor & elevator core cleanly
          const inElevCore = (nx >= -7.5 && nx <= -4.5 && nz >= 16.4 && nz <= 20.4);
          if (inElevCore) {
            if (nx < -7.25 || nx > -4.75 || nz < 16.45) {
              return { blocked: true, reason: 'Elevator Cabin Wall' };
            }
            if (nz > 19.65 && typeof targetCabDoorOpen === 'number' && targetCabDoorOpen < 0.45) {
              return { blocked: true, reason: 'Elevator Doors Closed' };
            }
            return { blocked: false, reason: '' };
          }
          const r = Math.hypot(nx, nz);
          if (r > 36.8) {
            return { blocked: true, reason: 'FET Exterior Curtain Wall' };
          }
          if (floorIdx >= 1 && r < 16.7) {
            return { blocked: true, reason: 'Atrium Glass Balustrade' };
          }
        }
        return { blocked: false, reason: '' };
      }

      function resolveFirstPersonCollision(currPos, nextPos, floorIdx) {
        const hitFull = isBlockedAtXZ(nextPos.x, nextPos.z, floorIdx);
        if (!hitFull.blocked) {
          return { pos: nextPos.clone(), collided: false, reason: '' };
        }
        // Try clean single-axis wall sliding along X then Z
        const hitSlideX = isBlockedAtXZ(nextPos.x, currPos.z, floorIdx);
        if (!hitSlideX.blocked) {
          return { pos: new THREE.Vector3(nextPos.x, nextPos.y, currPos.z), collided: true, reason: hitFull.reason };
        }
        const hitSlideZ = isBlockedAtXZ(currPos.x, nextPos.z, floorIdx);
        if (!hitSlideZ.blocked) {
          return { pos: new THREE.Vector3(currPos.x, nextPos.y, nextPos.z), collided: true, reason: hitFull.reason };
        }
        return { pos: currPos.clone(), collided: true, reason: hitFull.reason };
      }

      const trackCumDists = [];
      if (fppTrackRaw.length > 0) {
        let accD = 0.0;
        for (let i = 0; i < fppTrackRaw.length; i++) {
          if (i > 0) {
            const p0 = fppTrackRaw[i - 1];
            const p1 = fppTrackRaw[i];
            accD += Math.hypot(p1.x - p0.x, p1.y - p0.y, p1.z - p0.z);
          }
          trackCumDists.push(accD);
        }
        fppState.totalDistM = accD;
      }

      function wrapAngleDelta(a) {
        while (a > Math.PI) a -= Math.PI * 2;
        while (a < -Math.PI) a += Math.PI * 2;
        return a;
      }

      // Reusable scratch vectors (zero per-frame heap allocation churn)
      const _camEyeVec = new THREE.Vector3();
      const _camLookVec = new THREE.Vector3();
      const _camOffsetVec = new THREE.Vector3();
      const _camEuler = new THREE.Euler(0, 0, 0, 'YXZ');
      const _sampVA = new THREE.Vector3();
      const _sampVB = new THREE.Vector3();
      const _sampOutPos = new THREE.Vector3();
      const _sampLookPos = new THREE.Vector3();

      function fillDynamicTrackPos(pt, targetVec) {
        const extraY = (pt && typeof pt.floor === 'number' && pt.floor >= 0 && pt.floor < 5 && fetFloorGroups[pt.floor])
          ? fetFloorGroups[pt.floor].position.y
          : 0.0;
        return targetVec.set(pt.x, pt.y + extraY, pt.z);
      }

      function sampleFppTrackAtDist(targetDist) {
        if (fppTrackRaw.length === 0) {
          return {
            pos: _sampOutPos.set(20, 0.15, 140),
            floor: -1,
            stepIndex: 0,
            segmentKind: 'start',
            openDoors: false,
            canteenInterior: false,
            dirYaw: 0.0
          };
        }
        const clamped = Math.max(0.0, Math.min(fppState.totalDistM, targetDist));
        let segIdx = 0;
        for (let i = 0; i < trackCumDists.length - 1; i++) {
          if (clamped >= trackCumDists[i] && clamped <= trackCumDists[i + 1]) {
            segIdx = i;
            break;
          }
          segIdx = trackCumDists.length - 2;
        }
        const d0 = trackCumDists[segIdx];
        const d1 = trackCumDists[Math.min(segIdx + 1, trackCumDists.length - 1)];
        const span = Math.max(0.0001, d1 - d0);
        const alpha = (clamped - d0) / span;
        const ptA = fppTrackRaw[segIdx];
        const ptB = fppTrackRaw[Math.min(segIdx + 1, fppTrackRaw.length - 1)];

        fillDynamicTrackPos(ptA, _sampVA);
        fillDynamicTrackPos(ptB, _sampVB);
        _sampOutPos.lerpVectors(_sampVA, _sampVB, alpha);

        // Blend near and further look-ahead points for natural corner anticipation & compute turn sharpness
        const lookDistNear = Math.min(fppState.totalDistM, clamped + 2.4);
        const lookDistFar = Math.min(fppState.totalDistM, clamped + 5.2);
        let lookSeg = segIdx;
        for (let j = segIdx; j < trackCumDists.length - 1; j++) {
          if (lookDistNear >= trackCumDists[j] && lookDistNear <= trackCumDists[j + 1]) {
            lookSeg = j;
            break;
          }
          lookSeg = trackCumDists.length - 2;
        }
        const ld0 = trackCumDists[lookSeg];
        const ld1 = trackCumDists[Math.min(lookSeg + 1, trackCumDists.length - 1)];
        const lSpan = Math.max(0.0001, ld1 - ld0);
        const lAlpha = (lookDistNear - ld0) / lSpan;
        fillDynamicTrackPos(fppTrackRaw[lookSeg], _sampVA);
        fillDynamicTrackPos(fppTrackRaw[Math.min(lookSeg + 1, fppTrackRaw.length - 1)], _sampVB);
        _sampLookPos.lerpVectors(_sampVA, _sampVB, lAlpha);

        let farSeg = lookSeg;
        for (let k = lookSeg; k < trackCumDists.length - 1; k++) {
          if (lookDistFar >= trackCumDists[k] && lookDistFar <= trackCumDists[k + 1]) {
            farSeg = k;
            break;
          }
          farSeg = trackCumDists.length - 2;
        }
        const fl0 = trackCumDists[farSeg];
        const fl1 = trackCumDists[Math.min(farSeg + 1, trackCumDists.length - 1)];
        const fAlpha = (lookDistFar - fl0) / Math.max(0.0001, fl1 - fl0);
        fillDynamicTrackPos(fppTrackRaw[farSeg], _sampVA);
        fillDynamicTrackPos(fppTrackRaw[Math.min(farSeg + 1, fppTrackRaw.length - 1)], _sampVB);
        _sampVA.lerpVectors(_sampVA, _sampVB, fAlpha);

        let dx = (_sampLookPos.x * 0.65 + _sampVA.x * 0.35) - _sampOutPos.x;
        let dz = (_sampLookPos.z * 0.65 + _sampVA.z * 0.35) - _sampOutPos.z;
        const activeKind = ptB.segment_kind || ptA.segment_kind || 'walk';
        if (Math.hypot(dx, dz) < 0.08 && segIdx < fppTrackRaw.length - 1) {
          dx = ptB.x - ptA.x;
          dz = ptB.z - ptA.z;
        }
        let dirYaw = (Math.hypot(dx, dz) > 0.02) ? Math.atan2(-dx, -dz) : fppState.yaw;
        if (activeKind === 'elevator' || activeKind === 'elev_cabin_board' || activeKind === 'elev_arrive_open') {
          // Inside elevator cab face South doors (+Z => yaw = PI) cleanly
          dirYaw = Math.PI;
        }

        return {
          pos: _sampOutPos,
          floor: alpha > 0.5 ? ptB.floor : ptA.floor,
          stepIndex: ptB.step_index != null ? ptB.step_index : segIdx,
          segIdx: segIdx,
          segmentKind: activeKind,
          zoneTag: String(ptB.zone_tag || ptA.zone_tag || ''),
          openDoors: Boolean(ptA.open_doors || ptB.open_doors),
          canteenInterior: Boolean(ptB.canteen_interior || (alpha > 0.65 && ptA.canteen_interior)),
          dirYaw
        };
      }

      function inferAreaLabel(posVec, floorIdx, segKind, zoneTag) {
        if (segKind === 'elevator' || segKind === 'elev_cabin_board' || segKind === 'elev_arrive_open') {
          return 'FET Elevator Core';
        }
        if (Math.abs(posVec.x - 65.0) < 19.0 && Math.abs(posVec.z - 20.0) < 13.0) {
          return 'SBMJCE Canteen Interior';
        }
        if (Math.abs(posVec.x - 65.0) < 22.0 && posVec.z >= 30.0 && posVec.z <= 42.0) {
          return 'Canteen Plaza & Entrance';
        }
        if (floorIdx >= 0) {
          return floorIdx === 0 ? 'FET Ground Foyer & Corridor' : ('FET Floor ' + floorIdx + ' Corridor');
        }
        if (posVec.z > 125.0) return 'Main Entrance Gate (NH-948)';
        if (Math.hypot(posVec.x, posVec.z) < 48.0) return 'FET Approach Plaza';
        if (zoneTag.includes('PLAYGROUND')) return 'Sports Playground Plaza';
        return 'Campus Outdoor Promenade';
      }

      function setFirstPersonPosition(posVec, floorIdx, isManual = false) {
        if (posVec) fppState.pos.set(posVec.x, posVec.y, posVec.z);
        if (typeof floorIdx === 'number') fppState.floor = floorIdx;
        if (isManual) fppState.manualPosOverride = true;
        navigatorRig.root.position.copy(fppState.pos);
      }

      function applyInteriorAndMarkerVisibility(posVec, openDoorsFlag, canteenInteriorFlag, segKind = '') {
        const nearCanteenEntrance = Math.abs(posVec.x - 65.0) < 16.0 && posVec.z >= 14.0 && posVec.z <= 40.0;
        if ((openDoorsFlag || nearCanteenEntrance) && targetDoorsOpen < 0.9) {
          targetDoorsOpen = 1.0;
          if (btnDoorsToggle) btnDoorsToggle.classList.toggle('active', true);
        }
        const inCanteenNow = Boolean(canteenInteriorFlag) || (Math.abs(posVec.x - 65.0) < 18.0 && posVec.z >= 10.0 && posVec.z <= 39.0);
        if (locationMeshMap['OUT_DINING_COMPLEX']) {
          locationMeshMap['OUT_DINING_COMPLEX'].visible = !(inCanteenNow && fppState.mode === 'first_person') && !canteenCutawayActive;
        }
        if (buildingGroupMap['BLD_DINING']) {
          buildingGroupMap['BLD_DINING'].children.forEach(ch => {
            if (ch.isSprite) ch.visible = !(inCanteenNow && fppState.mode === 'first_person') && !canteenCutawayActive;
          });
        }

        const inImmersive = (fppState.mode === 'first_person' || fppState.mode === 'third_person');
        if (typeof syncRouteAppearanceForMode === 'function') {
          syncRouteAppearanceForMode();
        }
        // Shrink bulky outdoor location prisms AND hide distracting indoor elevator/stair/door proxy cubes in FPP/TPP
        Object.keys(locationMeshMap).forEach(lid => {
          const lm = locationMeshMap[lid];
          if (!lm || lid === 'OUT_DINING_COMPLEX') return;
          const ld = lm.userData && lm.userData.locationData;
          if (!ld) return;
          if (ld.is_outdoor) {
            if (inImmersive) {
              lm.scale.set(0.28, 0.08, 0.28);
              if (lm.userData.gem) lm.userData.gem.visible = false;
            } else {
              lm.scale.set(1.0, 1.0, 1.0);
              if (lm.userData.gem) lm.userData.gem.visible = true;
            }
          } else {
            const cat = String(ld.category || '').toLowerCase();
            const isConnectorProxy = (cat === 'elevator' || cat === 'stairs' || cat === 'entrance' || cat === 'lobby');
            const nearNode = lm.position.distanceTo(camera.position) < 6.5;
            if (inImmersive && (isConnectorProxy || nearNode)) {
              lm.visible = false;
              if (lm.userData.gem) lm.userData.gem.visible = false;
            } else {
              lm.visible = true;
              if (lm.userData.gem) lm.userData.gem.visible = !inImmersive;
            }
          }
        });

        // Coordinate Elevator Doors & Interior Cabin Display smoothly with active walker position
        if (typeof activeElevLandingFloor !== 'undefined') {
          const curFl = Math.max(0, Math.min(4, Math.round(fppState.floor >= 0 ? fppState.floor : 0)));
          const distPortal = Math.hypot(posVec.x + 6.0, posVec.z - 19.6);
          const inCabOrPortal = segKind === 'elev_approach' || segKind === 'elev_enter' || segKind === 'elev_cabin_board' || segKind === 'elevator' || segKind === 'elev_arrive_open' || segKind === 'elev_exit';
          const nearManualPortal = fppState.floor >= 0 && distPortal < 5.0;
          if (inCabOrPortal || nearManualPortal) {
            activeElevLandingFloor = curFl;
            if (segKind === 'elevator' || segKind === 'elev_cabin_board') {
              targetCabDoorOpen = 0.0;
            } else {
              targetCabDoorOpen = 1.0;
            }
            const flBaseY = (typeof floorElevations !== 'undefined' && floorElevations[curFl] !== undefined) ? floorElevations[curFl] : 0.2;
            if (elevatorCab) {
              elevatorCab.position.y = (segKind === 'elevator' ? posVec.y + 1.38 : flBaseY + 0.82 + 1.43);
            }
            if (typeof updateElevCabDisplay === 'function') {
              const elevLabel = segKind === 'elevator'
                ? 'IN TRANSIT'
                : (segKind === 'elev_arrive_open' || segKind === 'elev_exit' ? 'DOORS OPENING' : 'BOARDING');
              updateElevCabDisplay(curFl, elevLabel);
            }
          } else {
            targetCabDoorOpen = 0.0;
          }
        }

        if (navAvatarGroup) {
          navAvatarGroup.visible = !inImmersive;
        }
        if (routeStartPinMesh) {
          routeStartPinMesh.visible = !inImmersive;
        }
        if (routeDestPinMesh) {
          routeDestPinMesh.visible = !inImmersive;
        }
        if (locationMeshMap['OUT_GATE_MAIN']) {
          const nearGate = locationMeshMap['OUT_GATE_MAIN'].position.distanceTo(posVec) < 4.5;
          locationMeshMap['OUT_GATE_MAIN'].visible = !(inImmersive && nearGate);
        }
      }

      function seekRouteDistance(distM) {
        if (fppTrackRaw.length < 2) return null;
        fppState.manualPosOverride = false;
        fppState.distTraveledM = Math.max(0.0, Math.min(fppState.totalDistM, Number(distM) || 0.0));
        if (fppState.distTraveledM >= fppState.totalDistM) {
          fppState.walkState = 'ARRIVED';
        }
        const samp = sampleFppTrackAtDist(fppState.distTraveledM);
        setFirstPersonPosition(samp.pos, samp.floor, false);
        setFirstPersonDirection(samp.dirYaw, fppState.pitch);
        navigatorRig.root.rotation.y = samp.dirYaw;
        applyInteriorAndMarkerVisibility(samp.pos, samp.openDoors, samp.canteenInterior, samp.segmentKind);
        if (typeof cabDoorOpenProg !== 'undefined') {
          cabDoorOpenProg = targetCabDoorOpen;
          if (typeof updateElevatorDoorsAnimation === 'function') updateElevatorDoorsAnimation(1.0);
        }
        updateFirstPersonCamera(1.0, 0.0);
        updateFppHudUI(samp);
        if (typeof updateSmartLabels === 'function') updateSmartLabels();
        return samp;
      }

      function seekRouteFraction(frac) {
        const clampedF = Math.max(0.0, Math.min(1.0, Number(frac) || 0.0));
        return seekRouteDistance(fppState.totalDistM * clampedF);
      }

      function setFirstPersonDirection(yawRad, pitchRad = -0.025) {
        if (typeof yawRad === 'number' && Number.isFinite(yawRad)) {
          fppState.yaw = yawRad;
        }
        if (typeof pitchRad === 'number' && Number.isFinite(pitchRad)) {
          fppState.pitch = Math.max(-0.55, Math.min(0.45, pitchRad));
        }
      }

      function syncCameraModePills(activeMode) {
        const grpCam = document.getElementById('group-cameras');
        if (grpCam) {
          grpCam.querySelectorAll('.hud-btn').forEach(b => b.classList.remove('active'));
          const mapBtnId = activeMode === 'first_person' ? 'btn-cam-fpp' :
            (activeMode === 'third_person' ? 'btn-cam-tpp' :
            (activeMode === 'follow_route' ? 'btn-cam-follow-route' :
            (activeMode === 'free_camera' ? 'btn-cam-free' : 'btn-cam-overview')));
          const activeEl = document.getElementById(mapBtnId);
          if (activeEl) activeEl.classList.add('active');
        }
        const pairs = [
          [btnModeFpp, activeMode === 'first_person'],
          [btnModeTpp, activeMode === 'third_person'],
          [btnModeRoute, activeMode === 'follow_route'],
          [btnModeFree, activeMode === 'free_camera'],
          [topBtnCamFpp, activeMode === 'first_person'],
          [topBtnCamTpp, activeMode === 'third_person'],
        ];
        pairs.forEach(([el, on]) => {
          if (el) el.classList.toggle('active', Boolean(on));
        });
      }

      function updateFppHudUI(sampleInfo = null) {
        if (!fppHud) return;
        const hasTrack = fppTrackRaw.length > 1;
        if (!hasTrack) {
          fppHud.classList.remove('visible');
          return;
        }
        const inCameraView = fppState.mode !== 'overview';
        const hudShowing = inCameraView && fppState.walkState !== 'ENDED';
        const inImmersive = (fppState.mode === 'first_person' || fppState.mode === 'third_person');
        document.body.classList.toggle('fpp-ui-active', hudShowing);
        document.body.classList.toggle('fpp-ui-immersive', hudShowing && inImmersive);
        fppHud.classList.toggle('visible', hudShowing);

        const hudTopEl = document.querySelector('.hud-bar-top');
        if (hudShowing && hudTopEl && window.innerWidth > 768) {
          fppHud.style.paddingTop = Math.round(hudTopEl.getBoundingClientRect().height + 16) + 'px';
        } else {
          fppHud.style.paddingTop = '14px';
        }

        if (fppHud.classList.contains('visible')) {
          if (navCard) navCard.classList.add('hidden');
          if (locationCard && fppState.mode === 'first_person') locationCard.classList.add('hidden');
        } else if (navWaypoints && navWaypoints.length > 1 && fppState.walkState !== 'ENDED') {
          if (navCard) navCard.classList.remove('hidden');
        }

        const remDist = Math.max(0, fppState.totalDistM - fppState.distTraveledM);
        const progressPct = fppState.totalDistM > 0.1
          ? Math.min(100, Math.max(0, Math.round((fppState.distTraveledM / fppState.totalDistM) * 100)))
          : 0;
        const speedMult = fppState.speedMultipliers[fppState.speedMultIdx] || 1.0;
        const activeSpeed = fppState.walkSpeedBase * speedMult;
        const etaSec = remDist > 0 ? Math.round(remDist / activeSpeed) : 0;

        if (fppDestEl) {
          fppDestEl.innerText = 'DESTINATION: ' + String(fppData.destination_name || 'CAMPUS').toUpperCase();
        }
        if (fppDistTopEl) fppDistTopEl.innerText = Math.round(remDist) + ' m remaining';
        if (fppRemDistEl) fppRemDistEl.innerText = remDist.toFixed(1) + ' m';
        if (fppEtaEl) fppEtaEl.innerText = etaSec >= 60 ? (Math.floor(etaSec / 60) + 'm ' + (etaSec % 60) + 's') : (etaSec + ' s');
        if (fppFloorReadout) fppFloorReadout.innerHTML = 'Level: <b>' + formatFloorShort(fppState.floor) + '</b>';

        fppState.areaName = inferAreaLabel(
          fppState.pos,
          fppState.floor,
          sampleInfo ? sampleInfo.segmentKind : '',
          sampleInfo ? sampleInfo.zoneTag : ''
        );
        if (fppAreaNameEl) {
          fppAreaNameEl.innerText = fppState.areaName.toUpperCase();
        }
        if (fppCamReadoutEl) {
          const modeLabelMap = {
            first_person: '1ST PERSON',
            third_person: '3RD PERSON',
            follow_route: 'FOLLOW ROUTE',
            free_camera: 'FREE CAMERA',
            overview: 'OVERVIEW'
          };
          fppCamReadoutEl.innerText = modeLabelMap[fppState.mode] || '1ST PERSON';
        }
        if (fppProgressFill) fppProgressFill.style.width = progressPct + '%';
        if (fppProgressPct) fppProgressPct.innerText = progressPct + '%';
        if (fppCollisionCue) {
          const showCol = performance.now() < fppState.collisionBannerUntil;
          fppCollisionCue.classList.toggle('visible', showCol);
          if (showCol && fppState.lastCollisionReason) {
            fppCollisionCue.innerText = '🚧 ' + fppState.lastCollisionReason + ' — clearance maintained';
          }
        }

        const isLive = fppState.liveAnchored;
        const liveFix = (DATA.live_navigation && DATA.live_navigation.fix) ? DATA.live_navigation.fix : null;
        const liveSrc = liveFix ? String(liveFix.source_type || 'none') : 'none';
        const liveAcc = liveFix && typeof liveFix.accuracy_m === 'number' ? Number(liveFix.accuracy_m) : 0;
        const lowConfLive = Boolean(isLive && liveFix && (liveFix.confidence === 'low' || (liveSrc === 'gps' && liveAcc > 25.0)));

        if (fppPosModeEl) {
          fppPosModeEl.innerText = isLive
            ? (liveSrc === 'qr_checkpoint' ? 'LIVE QR CHECKPOINT ANCHORED' : 'LIVE GPS / QR POSITIONING')
            : 'SIMULATED WALKTHROUGH — NOT LIVE POSITIONING';
          fppPosModeEl.classList.toggle('sim', !isLive);
        }
        if (fppSpeedReadout) {
          if (isLive) {
            fppSpeedReadout.innerHTML = liveSrc === 'qr_checkpoint'
              ? 'Anchor: <b>Confirmed Indoor QR</b>'
              : ('GPS Fix: <b>±' + Math.round(liveAcc) + ' m</b>');
          } else {
            fppSpeedReadout.innerHTML = 'Sim Speed: <b>' + activeSpeed.toFixed(1) + ' m/s (' + speedMult + 'x)</b>';
          }
        }
        if (fppExtBadge) {
          const showExt = Boolean(fppData.is_exterior_only_dest) && (fppState.walkState === 'ARRIVED' || remDist < 18.0);
          if (lowConfLive) {
            fppExtBadge.innerText = 'LOW CONFIDENCE — CONFIRM POSITION';
            fppExtBadge.style.display = 'inline-block';
          } else {
            fppExtBadge.innerText = 'EXTERIOR APPROACH ONLY';
            fppExtBadge.style.display = showExt ? 'inline-block' : 'none';
          }
        }

        if (fppWalkStateEl) {
          fppWalkStateEl.className = 'fpp-badge ' + (
            fppState.walkState === 'ARRIVED' ? 'arrived' :
            (fppState.walkState === 'PAUSED' ? 'paused' :
            (fppState.walkState === 'WALKING' ? '' : 'ready'))
          );
          fppWalkStateEl.innerText =
            fppState.walkState === 'WALKING' ? 'NAVIGATION ACTIVE' :
            fppState.walkState === 'PAUSED' ? 'PAUSED' :
            fppState.walkState === 'ARRIVED' ? 'YOU HAVE ARRIVED' : 'READY TO WALK';
        }

        // Phase 19 Step Guidance Text Mapping
        const stepIdx = sampleInfo ? Math.min(sampleInfo.stepIndex || 0, Math.max(0, (fppData.steps || []).length - 1)) : 0;
        const gStep = (fppData.steps && fppData.steps[stepIdx]) ? fppData.steps[stepIdx] : null;
        if (fppTurnTitleEl && fppDirIconEl && fppTurnSubEl) {
          if (fppState.walkState === 'ARRIVED') {
            fppDirIconEl.innerText = '🎯';
            fppTurnTitleEl.innerText = 'Arrived at ' + (fppData.destination_name || 'Destination') + '!';
            fppTurnSubEl.innerText = fppData.is_exterior_only_dest
              ? 'EXTERIOR APPROACH ONLY — Interior layout not modeled.'
              : 'Walkthrough completed cleanly.';
          } else if (sampleInfo && (sampleInfo.segmentKind === 'elevator' || sampleInfo.segmentKind === 'elev_cabin_board' || sampleInfo.segmentKind === 'elev_arrive_open' || sampleInfo.segmentKind === 'elev_approach' || sampleInfo.segmentKind === 'elev_enter' || sampleInfo.segmentKind === 'elev_exit')) {
            fppDirIconEl.innerText = '🛗';
            fppTurnTitleEl.innerText = gStep ? gStep.text : 'Using FET accessible elevator between floors.';
            fppTurnSubEl.innerText =
              sampleInfo.segmentKind === 'elev_approach' ? 'Elevator landing doors opening ahead...' :
              (sampleInfo.segmentKind === 'elev_cabin_board' ? 'Inside illuminated cabin · Doors closing for vertical transit' :
              (sampleInfo.segmentKind === 'elevator' ? 'Elevator rising to ' + formatFloorShort(fppState.floor) :
              'Arrived at floor · Exiting sliding elevator doors'));
          } else if (sampleInfo && (sampleInfo.segmentKind === 'canteen_entrance' || sampleInfo.segmentKind === 'canteen_interior')) {
            fppDirIconEl.innerText = '🍽️';
            fppTurnTitleEl.innerText = 'Entering SBMJCE Canteen via South Double Doors -> Serving Counter ahead';
            fppTurnSubEl.innerText = '⚠️ Note: Physical canteen ramp slope & door audit status UNVERIFIED';
          } else if (gStep) {
            fppDirIconEl.innerText = gStep.icon || '🚶';
            fppTurnTitleEl.innerText = gStep.text;
            fppTurnSubEl.innerText = gStep.accessibility_advisory || (gStep.landmark_hint ? ('Target: ' + gStep.landmark_hint) : 'WASD / Arrows explore · Space Pause · ESC Exit');
          }
        }

        if (fppArrivalBanner) {
          fppArrivalBanner.classList.toggle('visible', fppState.walkState === 'ARRIVED');
          if (fppArrivalDest && fppState.walkState === 'ARRIVED') {
            fppArrivalDest.innerText = 'Destination: ' + (fppData.destination_name || 'Campus Destination');
          }
        }
        if (btnFppWalk && btnFppPause && btnFppResume) {
          btnFppWalk.style.display = (fppState.walkState === 'READY_TO_WALK' || fppState.walkState === 'ENDED') ? 'inline-block' : 'none';
          btnFppPause.style.display = (fppState.walkState === 'WALKING') ? 'inline-block' : 'none';
          btnFppResume.style.display = (fppState.walkState === 'PAUSED') ? 'inline-block' : 'none';
        }
        if (btnFppSpeed) btnFppSpeed.innerText = speedMult + 'x';
      }

      function updateFirstPersonCamera(delta = 0.016, elapsed = 0.0) {
        const isMoving = fppState.currentSpeedMps > 0.14 && !fppState.liveAnchored;
        const speedNorm = Math.min(1.0, fppState.currentSpeedMps / Math.max(0.5, fppState.walkSpeedBase));
        const bobScale = (isMoving && !isReducedMotion && fppState.floor !== null && Math.abs(fppState.walkCyclePhase) > 0.01) ? speedNorm : 0.0;
        const bobOffset = (fppState.headBobAmp * bobScale) * Math.sin(fppState.walkCyclePhase * 2.0);
        const swayOffset = (0.007 * bobScale) * Math.cos(fppState.walkCyclePhase);

        const effYaw = fppState.yaw + fppState.userLookYawOffset;
        const effPitch = fppState.pitch + fppState.userLookPitchOffset;

        _camEyeVec.set(
          fppState.pos.x + Math.cos(effYaw) * swayOffset,
          fppState.pos.y + fppState.eyeHeightM + bobOffset,
          fppState.pos.z - Math.sin(effYaw) * swayOffset
        );

        camera.position.lerp(_camEyeVec, delta >= 0.9 ? 1.0 : Math.min(1.0, delta * 12.0));
        _camEuler.set(effPitch, effYaw, 0.0, 'YXZ');
        camera.quaternion.setFromEuler(_camEuler);

        if (navigatorRig.fpHandsGroup) {
          navigatorRig.fpHandsGroup.visible = (fppState.mode === 'first_person' && isMoving && !isReducedMotion);
          if (navigatorRig.fpHandsGroup.visible) {
            navigatorRig.fpLeftHand.position.y = -0.30 + Math.sin(fppState.walkCyclePhase) * 0.014 * speedNorm;
            navigatorRig.fpRightHand.position.y = -0.30 - Math.sin(fppState.walkCyclePhase) * 0.014 * speedNorm;
          }
        }
      }

      function followNavigator(delta = 0.016, elapsed = 0.0) {
        if (fppState.mode === 'first_person') {
          controls.enabled = false;
          navigatorRig.bodyGroup.visible = false;
          navigatorRig.shadowDisc.visible = true;
          updateFirstPersonCamera(delta, elapsed);
        } else if (fppState.mode === 'third_person') {
          controls.enabled = false;
          navigatorRig.bodyGroup.visible = true;
          if (navigatorRig.fpHandsGroup) navigatorRig.fpHandsGroup.visible = false;
          const sinY = Math.sin(fppState.yaw);
          const cosY = Math.cos(fppState.yaw);
          // Camera positioned behind (+localZ = +sinY,+cosY) & above human torso
          _camOffsetVec.set(
            fppState.pos.x + sinY * 6.8,
            fppState.pos.y + 3.6,
            fppState.pos.z + cosY * 6.8
          );
          _camLookVec.set(
            fppState.pos.x - sinY * 3.5,
            fppState.pos.y + 1.45,
            fppState.pos.z - cosY * 3.5
          );
          camera.position.lerp(_camOffsetVec, Math.min(1.0, delta * 6.5));
          controls.target.lerp(_camLookVec, Math.min(1.0, delta * 8.0));
          camera.lookAt(controls.target);
        } else if (fppState.mode === 'follow_route') {
          controls.enabled = true;
          navigatorRig.bodyGroup.visible = true;
          if (navigatorRig.fpHandsGroup) navigatorRig.fpHandsGroup.visible = false;
          _camLookVec.set(fppState.pos.x, fppState.pos.y + 1.5, fppState.pos.z);
          controls.target.lerp(_camLookVec, Math.min(1.0, delta * 5.0));
        } else {
          controls.enabled = true;
          navigatorRig.bodyGroup.visible = fppTrackRaw.length > 1;
          if (navigatorRig.fpHandsGroup) navigatorRig.fpHandsGroup.visible = false;
        }
      }

      function enableFirstPersonMode(initialJump = false) {
        fppState.mode = 'first_person';
        fppState.userLookYawOffset = 0.0;
        fppState.userLookPitchOffset = 0.0;
        isCameraFollowingNav = false;
        isAutoRotating = false;
        controls.autoRotate = false;
        controls.enabled = false;
        if (camera.fov !== fppState.fppFov) {
          camera.fov = fppState.fppFov;
          camera.updateProjectionMatrix();
        }
        outdoorGroup.visible = true;
        fetBuildingGroup.visible = true;
        activeFloorFilter = -1;
        for (let fl = 0; fl < 5; fl++) {
          fetFloorGroups[fl].visible = true;
        }
        navigatorRig.root.visible = true;
        navigatorRig.bodyGroup.visible = false;
        navigatorRig.shadowDisc.visible = true;
        if (initialJump) {
          updateFirstPersonCamera(1.0, 0.0);
        }
        const sCurr = sampleFppTrackAtDist(fppState.distTraveledM);
        applyInteriorAndMarkerVisibility(fppState.pos, sCurr.openDoors, sCurr.canteenInterior, sCurr.segmentKind);
        syncCameraModePills('first_person');
        updateFppHudUI(sCurr);
        if (typeof updateSmartLabels === 'function') updateSmartLabels();
        needsLabelUpdate = true;
      }

      function disableFirstPersonMode(nextMode = 'overview') {
        fppState.mode = nextMode;
        if (navigatorRig.fpHandsGroup) navigatorRig.fpHandsGroup.visible = false;
        if (locationMeshMap['OUT_DINING_COMPLEX'] && !canteenCutawayActive) {
          locationMeshMap['OUT_DINING_COMPLEX'].visible = true;
        }
        const targetFov = nextMode === 'third_person' ? 58 : fppState.defaultFov;
        if (camera.fov !== targetFov) {
          camera.fov = targetFov;
          camera.updateProjectionMatrix();
        }
        if (nextMode === 'free_camera' || nextMode === 'overview' || nextMode === 'follow_route') {
          controls.enabled = true;
          navigatorRig.bodyGroup.visible = fppTrackRaw.length > 1;
        }
        if (nextMode === 'third_person') {
          controls.enabled = false;
          navigatorRig.bodyGroup.visible = true;
          const sinY = Math.sin(fppState.yaw);
          const cosY = Math.cos(fppState.yaw);
          const pBehind = new THREE.Vector3(fppState.pos.x + sinY * 6.8, fppState.pos.y + 3.6, fppState.pos.z + cosY * 6.8);
          const pLook = new THREE.Vector3(fppState.pos.x - sinY * 3.5, fppState.pos.y + 1.45, fppState.pos.z - cosY * 3.5);
          tweenCamera(pBehind, pLook, 480);
        } else if (nextMode === 'follow_route') {
          const followCam = new THREE.Vector3(fppState.pos.x + 22, fppState.pos.y + 28, fppState.pos.z + 28);
          tweenCamera(followCam, fppState.pos.clone().add(new THREE.Vector3(0, 1.5, 0)), 520);
        } else if (nextMode === 'overview') {
          tweenCamera(getFramedCamPos(defaultBaseCam, defaultTarget), defaultTarget, 650);
        }
        applyInteriorAndMarkerVisibility(fppState.pos, false, false);
        syncCameraModePills(nextMode);
        updateFppHudUI(sampleFppTrackAtDist(fppState.distTraveledM));
        if (typeof updateSmartLabels === 'function') updateSmartLabels();
      }

      function resetFirstPersonCamera() {
        fppState.manualPosOverride = false;
        fppState.distTraveledM = 0.0;
        fppState.userLookYawOffset = 0.0;
        fppState.userLookPitchOffset = 0.0;
        const s0 = sampleFppTrackAtDist(0.0);
        setFirstPersonPosition(s0.pos, s0.floor, false);
        setFirstPersonDirection(s0.dirYaw, -0.025);
        navigatorRig.root.rotation.y = s0.dirYaw;
        applyInteriorAndMarkerVisibility(s0.pos, s0.openDoors, s0.canteenInterior);
        updateFirstPersonCamera(1.0, 0.0);
        updateFppHudUI(s0);
      }

      function updateNavigatorWalkCycle(delta, walkingActive, speedMps) {
        if (walkingActive && speedMps > 0.12 && !isReducedMotion) {
          const cadence = Math.max(2.6, speedMps * 4.4);
          fppState.walkCyclePhase += delta * cadence;
          const ampScale = Math.min(1.0, speedMps / Math.max(0.5, fppState.walkSpeedBase));
          const swing = Math.sin(fppState.walkCyclePhase) * 0.46 * ampScale;
          navigatorRig.leftLegPivot.rotation.x = swing;
          navigatorRig.rightLegPivot.rotation.x = -swing;
          navigatorRig.leftArmPivot.rotation.x = -swing * 0.70;
          navigatorRig.rightArmPivot.rotation.x = swing * 0.70;
          navigatorRig.bodyGroup.position.y = Math.abs(Math.sin(fppState.walkCyclePhase)) * 0.028 * ampScale;
        } else {
          // Return limbs calmly to standing stance when paused / elevator / arrived
          const relax = Math.min(1.0, delta * 9.0);
          navigatorRig.leftLegPivot.rotation.x += (0 - navigatorRig.leftLegPivot.rotation.x) * relax;
          navigatorRig.rightLegPivot.rotation.x += (0 - navigatorRig.rightLegPivot.rotation.x) * relax;
          navigatorRig.leftArmPivot.rotation.x += (0 - navigatorRig.leftArmPivot.rotation.x) * relax;
          navigatorRig.rightArmPivot.rotation.x += (0 - navigatorRig.rightArmPivot.rotation.x) * relax;
          navigatorRig.bodyGroup.position.y += (0 - navigatorRig.bodyGroup.position.y) * relax;
        }
      }

      function updateFppPerFrame(delta, elapsed) {
        if (fppTrackRaw.length < 2) return;
        fppState.frameTick += 1;

        // Check real Phase 19 live positioning integration (strictly separated from simulated demo)
        if (DATA.live_navigation && DATA.live_navigation.fix && !DATA.live_navigation.fix.simulated && DATA.live_navigation.fix.source_type !== 'none' && DATA.live_navigation.active && fppState.positionMode === 'LIVE_POSITIONING') {
          fppState.liveAnchored = true;
          fppState.manualPosOverride = false;
          fppState.currentSpeedMps = 0.0;
          const liveP = getFixWorldPos(DATA.live_navigation.fix);
          const lowConf = DATA.live_navigation.fix.confidence === 'low' || (DATA.live_navigation.fix.source_type === 'gps' && Number(DATA.live_navigation.fix.accuracy_m || 0) > 25.0);
          if (liveP && !lowConf) {
            setFirstPersonPosition(liveP, DATA.live_navigation.fix.floor, false);
            applyInteriorAndMarkerVisibility(liveP, false, false, '');
          }
          const liveSamp = sampleFppTrackAtDist(fppState.distTraveledM);
          updateNavigatorWalkCycle(delta, false, 0);
          followNavigator(delta, elapsed);
          updateFppHudUI(liveSamp);
          return;
        }
        fppState.liveAnchored = false;

        // Keyboard / Touch free exploration in First-Person Demo Mode with Real-Geometry Collision Solver
        const fwdInput = (fppState.keysDown['KeyW'] || fppState.keysDown['ArrowUp'] ? 1 : 0) - (fppState.keysDown['KeyS'] || fppState.keysDown['ArrowDown'] ? 1 : 0);
        const turnInput = (fppState.keysDown['KeyA'] || fppState.keysDown['ArrowLeft'] ? 1 : 0) - (fppState.keysDown['KeyD'] || fppState.keysDown['ArrowRight'] ? 1 : 0);

        let manualMoved = false;
        if (fppState.mode === 'first_person' && (Math.abs(fwdInput) > 0 || Math.abs(turnInput) > 0)) {
          const speedMult = fppState.speedMultipliers[fppState.speedMultIdx] || 1.0;
          if (Math.abs(turnInput) > 0) {
            fppState.userLookYawOffset += turnInput * delta * 1.55;
          }
          if (Math.abs(fwdInput) > 0) {
            const effYaw = fppState.yaw + fppState.userLookYawOffset;
            const stepLen = fwdInput * fppState.walkSpeedBase * speedMult * 1.5 * delta;
            const candX = fppState.pos.x - Math.sin(effYaw) * stepLen;
            const candZ = fppState.pos.z - Math.cos(effYaw) * stepLen;
            let candY = fppState.pos.y;
            if (fppState.floor < 0 && Math.abs(candX - 65.0) < 18.0 && Math.abs(candZ - 20.0) < 11.5) {
              candY = 0.34; // step smoothly onto Canteen tiled slab
            }
            const candVec = _sampVA.set(candX, candY, candZ);
            const colRes = resolveFirstPersonCollision(fppState.pos, candVec, fppState.floor);
            fppState.lastBlocked = colRes.collided;
            if (colRes.collided) {
              fppState.collisionBannerUntil = performance.now() + 1400;
              fppState.lastCollisionReason = colRes.reason;
            }
            setFirstPersonPosition(colRes.pos, fppState.floor, true);
            fppState.currentSpeedMps = fppState.walkSpeedBase * speedMult;
            manualMoved = !colRes.collided || colRes.pos.distanceToSquared(fppState.pos) > 0.0;
          }
        }

        const speedMult = fppState.speedMultipliers[fppState.speedMultIdx] || 1.0;
        const currTargetBase = fppState.walkSpeedBase * speedMult * 1.85;
        let sampPre = sampleFppTrackAtDist(fppState.distTraveledM);

        // Smooth acceleration, corner slowdown & final approach deceleration
        let targetSpeed = 0.0;
        if (fppState.walkState === 'WALKING' && !fppState.manualPosOverride) {
          // Elevator door choreography pause (0.6s on approach/board/arrive unless 4x or reducedMotion)
          const dwellKind = sampPre.segmentKind;
          const segTagKey = dwellKind + '_' + sampPre.segIdx;
          if (!isReducedMotion && speedMult <= 2.0 && (dwellKind === 'elev_approach' || dwellKind === 'elev_cabin_board' || dwellKind === 'elev_arrive_open') && fppState.elevDoneSegKey !== segTagKey) {
            fppState.elevDwellTimer += delta;
            if (fppState.elevDwellTimer >= 0.55) {
              fppState.elevDoneSegKey = segTagKey;
              fppState.elevDwellTimer = 0.0;
            }
          } else {
            fppState.elevDwellTimer = 0.0;
            const yawErr = Math.abs(wrapAngleDelta(sampPre.dirYaw - fppState.yaw));
            const turnSlowdown = Math.max(0.55, 1.0 - yawErr * 0.35);
            const remM = Math.max(0.0, fppState.totalDistM - fppState.distTraveledM);
            const arrivalEase = remM < 3.5 ? Math.max(0.32, remM / 3.5) : 1.0;
            const elevFactor = sampPre.segmentKind === 'elevator' ? 1.15 : 1.0;
            targetSpeed = currTargetBase * turnSlowdown * arrivalEase * elevFactor;
          }
        }

        if (manualMoved) {
          targetSpeed = fppState.walkSpeedBase * speedMult;
        }
        const rampRate = targetSpeed > fppState.currentSpeedMps ? fppState.accelRate : fppState.decelRate;
        fppState.currentSpeedMps += (targetSpeed - fppState.currentSpeedMps) * Math.min(1.0, delta * rampRate);
        if (Math.abs(fppState.currentSpeedMps) < 0.02 && targetSpeed === 0.0) {
          fppState.currentSpeedMps = 0.0;
        }

        let isAdvancing = false;
        if (fppState.walkState === 'WALKING' && !fppState.manualPosOverride && targetSpeed > 0.0) {
          isAdvancing = true;
          fppState.distTraveledM += fppState.currentSpeedMps * delta;
          if (fppState.distTraveledM >= fppState.totalDistM) {
            fppState.distTraveledM = fppState.totalDistM;
            fppState.walkState = 'ARRIVED';
            fppState.currentSpeedMps = 0.0;
            isAdvancing = false;
          }
        }

        const samp = sampleFppTrackAtDist(fppState.distTraveledM);
        if (!fppState.manualPosOverride) {
          setFirstPersonPosition(samp.pos, samp.floor, false);
          // Natural damped human turn rate clamping (max 2.8 rad/s)
          const dyaw = wrapAngleDelta(samp.dirYaw - fppState.yaw);
          const maxStepYaw = delta * 3.2;
          const appliedDeltaYaw = Math.max(-maxStepYaw, Math.min(maxStepYaw, dyaw * Math.min(1.0, delta * 5.2)));
          setFirstPersonDirection(fppState.yaw + appliedDeltaYaw, fppState.pitch);
          navigatorRig.root.rotation.y = fppState.yaw;
          applyInteriorAndMarkerVisibility(samp.pos, samp.openDoors, samp.canteenInterior, samp.segmentKind);
        } else {
          navigatorRig.root.rotation.y = fppState.yaw;
          applyInteriorAndMarkerVisibility(fppState.pos, false, false, '');
        }

        // Sync overview avatar beacon neatly along track when outside FPP/TPP
        if (navAvatarGroup && !fppState.manualPosOverride && fppState.mode === 'follow_route') {
          navAvatarGroup.position.copy(samp.pos);
        }

        const animatingLimbs = (isAdvancing || manualMoved) && samp.segmentKind !== 'elevator';
        updateNavigatorWalkCycle(delta, animatingLimbs, fppState.currentSpeedMps);
        followNavigator(delta, elapsed);
        updateFppHudUI(samp);
        if ((fppState.mode === 'first_person' || fppState.mode === 'third_person') && (fppState.frameTick % 6 === 0)) {
          if (typeof updateSmartLabels === 'function') updateSmartLabels();
        }
      }

      // 3. Control Wire-ups (HUD, Keyboard, Touch)
      if (btnFppWalk) {
        btnFppWalk.addEventListener('click', () => {
          if (fppState.walkState === 'ARRIVED' || fppState.walkState === 'ENDED') {
            resetFirstPersonCamera();
          }
          fppState.manualPosOverride = false;
          fppState.walkState = 'WALKING';
          fppState.userLookYawOffset = 0.0;
          if (fppState.mode === 'overview' || fppState.mode === 'free_camera') {
            enableFirstPersonMode(true);
          }
          updateFppHudUI(sampleFppTrackAtDist(fppState.distTraveledM));
        });
      }
      if (btnFppPause) {
        btnFppPause.addEventListener('click', () => {
          fppState.walkState = 'PAUSED';
          updateFppHudUI(sampleFppTrackAtDist(fppState.distTraveledM));
        });
      }
      if (btnFppResume) {
        btnFppResume.addEventListener('click', () => {
          fppState.manualPosOverride = false;
          fppState.walkState = 'WALKING';
          updateFppHudUI(sampleFppTrackAtDist(fppState.distTraveledM));
        });
      }
      if (btnFppSpeed) {
        btnFppSpeed.addEventListener('click', () => {
          fppState.speedMultIdx = (fppState.speedMultIdx + 1) % fppState.speedMultipliers.length;
          updateFppHudUI(sampleFppTrackAtDist(fppState.distTraveledM));
        });
      }
      function recalculateActiveRouteFromHud() {
        try {
          if (window.parent && window.parent.document) {
            const btns = Array.from(window.parent.document.querySelectorAll('button'));
            const calcBtn = btns.find(b => (b.innerText || '').includes('START CALCULATING'));
            if (calcBtn) { calcBtn.click(); return true; }
          }
        } catch (err) {}
        resetFirstPersonCamera();
        if (typeof rebuildRouteGeometry === 'function') rebuildRouteGeometry();
        return false;
      }
      if (btnFppRecalc) {
        btnFppRecalc.addEventListener('click', recalculateActiveRouteFromHud);
      }
      if (btnFppEnd) {
        btnFppEnd.addEventListener('click', () => {
          fppState.walkState = 'ENDED';
          disableFirstPersonMode('free_camera');
        });
      }
      if (btnFppOverview) {
        btnFppOverview.addEventListener('click', () => {
          disableFirstPersonMode('overview');
        });
      }
      if (btnFppArrivalOverview) {
        btnFppArrivalOverview.addEventListener('click', () => {
          disableFirstPersonMode('overview');
        });
      }

      function switchCameraModeFromUI(modeKey) {
        if (modeKey === 'first_person') {
          if (fppState.walkState === 'ENDED') fppState.walkState = 'PAUSED';
          enableFirstPersonMode(false);
        } else {
          disableFirstPersonMode(modeKey);
        }
      }

      if (btnModeFpp) btnModeFpp.addEventListener('click', () => switchCameraModeFromUI('first_person'));
      if (btnModeTpp) btnModeTpp.addEventListener('click', () => switchCameraModeFromUI('third_person'));
      if (btnModeRoute) btnModeRoute.addEventListener('click', () => switchCameraModeFromUI('follow_route'));
      if (btnModeFree) btnModeFree.addEventListener('click', () => switchCameraModeFromUI('free_camera'));
      if (topBtnCamFpp) topBtnCamFpp.addEventListener('click', () => switchCameraModeFromUI('first_person'));
      if (topBtnCamTpp) topBtnCamTpp.addEventListener('click', () => switchCameraModeFromUI('third_person'));

      // Break cleanly into Free Camera if user drags OrbitControls while in follow_route
      controls.addEventListener('start', () => {
        if (fppState.mode === 'follow_route') {
          fppState.mode = 'free_camera';
          syncCameraModePills('free_camera');
        }
      });

      // Mouse drag head-look while in First-Person mode (does not leave FPP)
      let fppDraggingLook = false;
      let fppLastMouseX = 0;
      let fppLastMouseY = 0;
      function onFppMouseDown(e) {
        if (fppState.mode === 'first_person' && e.button === 0) {
          fppDraggingLook = true;
          fppLastMouseX = e.clientX;
          fppLastMouseY = e.clientY;
        }
      }
      function onFppMouseMove(e) {
        if (!fppDraggingLook || fppState.mode !== 'first_person') return;
        const dx = e.clientX - fppLastMouseX;
        const dy = e.clientY - fppLastMouseY;
        fppLastMouseX = e.clientX;
        fppLastMouseY = e.clientY;
        fppState.userLookYawOffset -= dx * 0.0045;
        fppState.userLookPitchOffset = Math.max(-0.45, Math.min(0.40, fppState.userLookPitchOffset - dy * 0.0035));
      }
      function onFppMouseUp() { fppDraggingLook = false; }
      canvas.addEventListener('mousedown', onFppMouseDown);
      window.addEventListener('mousemove', onFppMouseMove);
      window.addEventListener('mouseup', onFppMouseUp);

      // Keyboard controls active inside viewer without blocking browser shortcuts
      canvas.setAttribute('tabindex', '0');
      function onFppKeyDown(e) {
        const tag = (document.activeElement && document.activeElement.tagName) || '';
        if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
        if (fppTrackRaw.length < 2) return;
        if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Space'].includes(e.code) && document.activeElement === canvas) {
          e.preventDefault();
        }
        fppState.keysDown[e.code] = true;
        if (e.code === 'Space' && (fppState.mode === 'first_person' || fppState.mode === 'third_person')) {
          fppState.walkState = (fppState.walkState === 'WALKING') ? 'PAUSED' : 'WALKING';
          updateFppHudUI(sampleFppTrackAtDist(fppState.distTraveledM));
        } else if (e.code === 'Escape' && fppState.mode === 'first_person') {
          disableFirstPersonMode('free_camera');
        }
      }
      function onFppKeyUp(e) { delete fppState.keysDown[e.code]; }
      window.addEventListener('keydown', onFppKeyDown);
      window.addEventListener('keyup', onFppKeyUp);

      window.__FPP_CLEANUP = () => {
        canvas.removeEventListener('mousedown', onFppMouseDown);
        window.removeEventListener('mousemove', onFppMouseMove);
        window.removeEventListener('mouseup', onFppMouseUp);
        window.removeEventListener('keydown', onFppKeyDown);
        window.removeEventListener('keyup', onFppKeyUp);
      };

      // Mobile touch D-Pad bindings
      function bindTouchHold(btnId, keyCode) {
        const el = document.getElementById(btnId);
        if (!el) return;
        el.addEventListener('pointerdown', (e) => { e.preventDefault(); fppState.keysDown[keyCode] = true; });
        el.addEventListener('pointerup', () => { delete fppState.keysDown[keyCode]; });
        el.addEventListener('pointerleave', () => { delete fppState.keysDown[keyCode]; });
        el.addEventListener('pointercancel', () => { delete fppState.keysDown[keyCode]; });
      }
      bindTouchHold('fpp-touch-fwd', 'KeyW');
      bindTouchHold('fpp-touch-back', 'KeyS');
      bindTouchHold('fpp-touch-left', 'KeyA');
      bindTouchHold('fpp-touch-right', 'KeyD');

      // Initial FPP setup when route is calculated or auto-entered
      if (fppTrackRaw.length > 1) {
        const sInit = sampleFppTrackAtDist(0.0);
        setFirstPersonPosition(sInit.pos, sInit.floor);
        setFirstPersonDirection(sInit.dirYaw, -0.025);
        navigatorRig.root.rotation.y = sInit.dirYaw;

        if (fppData.auto_enter_fpp || fppData.initial_camera_mode === 'first_person') {
          enableFirstPersonMode(true);
        } else if (fppData.initial_camera_mode === 'third_person') {
          disableFirstPersonMode('third_person');
        } else {
          updateFppHudUI(sInit);
        }
      }

      // Public controller API for programmatic verification & HUD introspection
      window.__CAMPUS_FPP_CONTROLLER = {
        enableFirstPersonMode,
        disableFirstPersonMode,
        setFirstPersonPosition: (v, fl) => setFirstPersonPosition(v, fl, true),
        seekRouteDistance,
        seekRouteFraction,
        updateFirstPersonCamera,
        followNavigator,
        setFirstPersonDirection,
        resetFirstPersonCamera,
        recalculateRoute: recalculateActiveRouteFromHud,
        resolveCollision: (nx, ny, nz, fl) => resolveFirstPersonCollision(fppState.pos, new THREE.Vector3(nx, ny, nz), fl),
        getCollisionBoxesCount: () => COLLISION_BOXES.length,
        switchCameraMode: switchCameraModeFromUI,
        startWalking: () => btnFppWalk && btnFppWalk.click(),
        pauseWalking: () => btnFppPause && btnFppPause.click(),
        resumeWalking: () => btnFppResume && btnFppResume.click(),
        endNavigation: () => btnFppEnd && btnFppEnd.click(),
        getState: () => ({
          mode: fppState.mode,
          walkState: fppState.walkState,
          positionMode: fppState.positionMode,
          areaName: fppState.areaName,
          fov: camera.fov,
          eyeHeightM: fppState.eyeHeightM,
          currentSpeedMps: Number(fppState.currentSpeedMps.toFixed(2)),
          progressPct: fppState.totalDistM > 0.1 ? Math.round((fppState.distTraveledM / fppState.totalDistM) * 100) : 0,
          camPos: { x: Number(camera.position.x.toFixed(2)), y: Number(camera.position.y.toFixed(2)), z: Number(camera.position.z.toFixed(2)) },
          navPos: { x: Number(fppState.pos.x.toFixed(2)), y: Number(fppState.pos.y.toFixed(2)), z: Number(fppState.pos.z.toFixed(2)) },
          yaw: Number(fppState.yaw.toFixed(3)),
          distTraveledM: Number(fppState.distTraveledM.toFixed(2)),
          totalDistM: Number(fppState.totalDistM.toFixed(2)),
          trackPointCount: fppTrackRaw.length,
          hudVisible: Boolean(fppHud && fppHud.classList.contains('visible')),
          arrivalVisible: Boolean(fppArrivalBanner && fppArrivalBanner.classList.contains('visible')),
          canteenOpenDoors: Boolean(targetDoorsOpen > 0.5),
          elevDoorOpen: Boolean(typeof cabDoorOpenProg === 'number' && cabDoorOpenProg > 0.35),
          collided: Boolean(fppState.lastBlocked),
          collisionBoxesCount: COLLISION_BOXES.length,
          routeFppVisible: Boolean(routeFppLineMesh && routeFppLineMesh.visible),
          routeOverviewVisible: Boolean(routeOverviewTube && routeOverviewTube.visible),
          navigatorBodyVisible: Boolean(navigatorRig.bodyGroup.visible),
          shadowDiscVisible: Boolean(navigatorRig.shadowDisc.visible),
          perf: window.SCENE_PERF_METRICS || null,
        }),
      };
    """

