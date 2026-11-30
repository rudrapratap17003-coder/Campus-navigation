"""Three.js 3D Digital Twin Engine for JAIN Global Campus & FET 5-Floor Building.

Phase 13 Architectural Visual Refinement:
1. FET Building Exterior Architecture:
   - Octagonal annular footprint with realistic structural mullions, curtain-wall glazing,
     spandrel panels, entrance portico canopy, and roof parapet walls.
   - Dedicated ADA-compliant West access ramp with handrails and south entrance colonnade.
   - Realistic multi-layered PBR materials: concrete, tinted glass, metal mullions, polished terrazzo.
2. Five-Floor Interior Detailing & Procedural Furnishings:
   - Ground to 4th Floor distinct architectural layouts.
   - Interior boundary wall partitions (1.8m height) defining real room volumes.
   - Procedural lightweight room furnishings:
     * Computer Labs: Workstation arrays with dual monitors and seating.
     * Research Labs: Heavy-duty workbenches, equipment racks, apparatus blocks.
     * Libraries: Bookshelf rows and central reading tables.
     * Smart Classrooms: Tiered student desks, podium, digital smart boards.
     * HPC Supercomputing Cluster: Server rack cabinets with glowing LED activity indicators.
     * Conference Halls & Dean/HOD Suites: Executive conference tables, chairs, display screens.
     * Amphitheater: 6-tier concentric stone seating steps and stage podium.
3. Realistic Outdoor JAIN Global Campus:
   - Kanakapura Road (NH-948) with lane markings and entrance zebra crosswalks.
   - Distinct architectural silhouettes for all major campus facilities:
     * Colosseum Arena (curved stadium bowl with classical colonnade pillars).
     * JIRS Aquatic Center (50m Olympic pool with lane floats, starting blocks, and glass pavilion).
     * Cricket Stadium (green turf oval, central clay pitch, boundary rope, 4-lane athletic track).
     * Dining Complex (2-story cafeteria with outdoor terrace and rooftop canopy).
     * Student Hostels (multi-block residential halls with balcony recesses).
     * Admin Block (corporate headquarters with entrance pediment and steps).
     * Aerospace Labs (barrel-vaulted testing hangar with tarmac apron).
   - Instanced 3D tree canopies, hedges, sidewalk curbs, and illuminated light bollards.
4. Advanced Exploration & Camera Controls:
   - OrbitControls with smooth damping.
   - Camera presets: Isometric, Top-Down, Front, Side (East), FET Close-up, Reset.
   - Modes: Exterior View, Cutaway/Interior View (translucent exterior walls), Floor Isolation, Exploded 5F View with guide rods.
   - Interactive Room Inspector with "🎯 Focus on Room" smooth camera lerp.
   - Traversal Animation Controls: Play, Pause, Speed (1x, 2x, 0.5x), Restart.
   - Accessibility Layer Toggles: Step-Free, Elevators, Stairs, Hazards.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from modules.campus_architecture import get_phase18_architecture_js, get_phase18_architecture_spec
from modules.campus_map import CampusMap, invalidate_cache
from modules.first_person_navigation import (
    build_first_person_route_plan,
    get_first_person_hud_css,
    get_first_person_hud_html,
    get_first_person_threejs_code,
)
from modules.navigation_instructions import compute_bearing_and_cardinal
from modules.obstacle_manager import ObstacleManager
from modules.route_finder import RouteFinder, RouteResult

JAIN_DATA_FILE: Path = Path(__file__).resolve().parent.parent / "data" / "jain_global_campus.json"

# Vertical Floor Elevation Configuration (Meters)
FLOOR_HEIGHT_STEP: float = 6.0
EXPLODED_HEIGHT_STEP: float = 14.0

FLOOR_ELEVATIONS: Dict[int, float] = {
    -1: 0.0,       # Outdoor Campus Ground Level
    0: 0.5,        # FET Ground Floor
    1: 6.5,        # FET First Floor
    2: 12.5,       # FET Second Floor
    3: 18.5,       # FET Third Floor
    4: 24.5,       # FET Fourth Floor
}

FLOOR_NAMES: Dict[int, str] = {
    -1: "Outdoor Campus",
    0: "Ground Floor",
    1: "First Floor",
    2: "Second Floor",
    3: "Third Floor",
    4: "Fourth Floor",
}

# Theme Palette & Architectural Colors
PALETTE = {
    "primary_bg": "#07130F",
    "secondary_bg": "#0D1F18",
    "card_bg": "#122820",
    "building_surface": "#1C382C",
    "building_roof": "#264D3D",
    "fet_slab": "#0F261D",
    "concrete": "#2A3B33",
    "mullion": "#1E293B",
    "glass": "#38BDF8",
    "primary_green": "#16A36A",
    "accent_mint": "#35D99A",
    "accessible_route": "#35D99A",
    "route_glow": "#F59E0B",
    "elevator_blue": "#60A5FA",
    "stairs_amber": "#F5B942",
    "blocked_red": "#F87171",
    "unknown_grey": "#9CAFA5",
    "road_color": "#1C2420",
    "grass_color": "#0B1D15",
    "track_red": "#8B3A2B",
    "pool_blue": "#0284C7",
    "text_white": "#F8FAFC",
}


_JAIN_MAP_INSTANCE: Optional[CampusMap] = None


def invalidate_jain_campus_cache() -> None:
    """Clear cached Jain CampusMap instance and underlying JSON file cache."""
    global _JAIN_MAP_INSTANCE
    _JAIN_MAP_INSTANCE = None
    invalidate_cache(JAIN_DATA_FILE)


def load_jain_campus_map(file_path: Optional[Path] = None, reload: bool = False) -> CampusMap:
    """Load the JAIN Global Campus and FET 5-Floor dataset into a CampusMap instance.

    Reuses cached base map for default JAIN_DATA_FILE and returns an isolated clone.
    """
    global _JAIN_MAP_INSTANCE
    target_path = file_path if file_path is not None else JAIN_DATA_FILE

    if target_path == JAIN_DATA_FILE and not reload:
        if _JAIN_MAP_INSTANCE is None:
            _JAIN_MAP_INSTANCE = CampusMap(target_path)
        return _JAIN_MAP_INSTANCE.clone()

    return CampusMap(target_path)


def get_jain_3d_locations_data(campus_map: CampusMap) -> List[Dict[str, Any]]:
    """Assemble structured 3D coordinates, floor attributes, and metadata for all locations."""
    locations_data: List[Dict[str, Any]] = []

    for loc in campus_map.get_all_locations():
        loc_id = loc["id"]
        floor = int(loc.get("floor", 0))
        cat = str(loc.get("category", "office")).lower()
        elev_y = FLOOR_ELEVATIONS.get(floor, 0.5)

        x_val = float(loc.get("x", 0.0))
        z_val = float(loc.get("y", 0.0))

        neighbors: List[Dict[str, Any]] = []
        if loc_id in campus_map.graph:
            for neighbor_id in campus_map.graph.neighbors(loc_id):
                neighbor_loc = campus_map.get_location(neighbor_id) or {}
                neighbors.append({
                    "id": neighbor_id,
                    "name": neighbor_loc.get("name", neighbor_id),
                    "floor": int(neighbor_loc.get("floor", 0)),
                })

        entry = {
            "id": loc_id,
            "name": loc.get("name", loc_id),
            "floor": floor,
            "floor_name": FLOOR_NAMES.get(floor, f"Floor {floor}"),
            "building": loc.get("building", "FET Engineering"),
            "category": cat,
            "is_outdoor": floor == -1,
            "pos": {
                "x": round(x_val, 2),
                "y": round(elev_y, 2),
                "z": round(z_val, 2),
            },
            "wheelchair_accessible": bool(loc.get("wheelchair_accessible", True)),
            "amenities": loc.get("amenities", ["Standard Campus Facility"]),
            "connected_locations": neighbors,
            "verification_status": str(loc.get("verification_status", "IMAGE_DERIVED")),
            "verification_source": str(loc.get("verification_source", "Official FET Evacuation Plan (2026)")),
            "confidence_level": str(loc.get("confidence_level", "High" if cat in ("lab", "elevator", "stairs") else "Moderate")),
            "department": str(loc.get("department", "")),
            "search_keywords": loc.get("search_keywords", []),
        }
        locations_data.append(entry)

    return locations_data


def get_jain_3d_pathways_data(
    campus_map: CampusMap,
    obstacle_manager: Optional[ObstacleManager] = None,
) -> List[Dict[str, Any]]:
    """Assemble structured 3D spatial geometry and operational state for all pathways."""
    pathways: List[Dict[str, Any]] = []
    seen_edges: Set[Tuple[str, str]] = set()

    blocked_edges: Set[Tuple[str, str]] = set()
    if obstacle_manager:
        try:
            blocked_edges = obstacle_manager.get_active_blocked_edges()
        except Exception:
            blocked_edges = set()

    for u, v, data in campus_map.graph.edges(data=True):
        edge_key = tuple(sorted([u, v]))
        if edge_key in seen_edges:
            continue
        seen_edges.add(edge_key)

        u_loc = campus_map.get_location(u) or {}
        v_loc = campus_map.get_location(v) or {}

        u_floor = int(u_loc.get("floor", 0))
        v_floor = int(v_loc.get("floor", 0))

        u_pos = {
            "x": float(u_loc.get("x", 0.0)),
            "y": FLOOR_ELEVATIONS.get(u_floor, 0.5),
            "z": float(u_loc.get("y", 0.0)),
        }
        v_pos = {
            "x": float(v_loc.get("x", 0.0)),
            "y": FLOOR_ELEVATIONS.get(v_floor, 0.5),
            "z": float(v_loc.get("y", 0.0)),
        }

        is_cross_floor = u_floor != v_floor
        has_elevator = bool(data.get("has_elevator", False))
        has_stairs = bool(data.get("has_stairs", False))
        has_ramp = bool(data.get("has_ramp", False))
        wheelchair_accessible = bool(data.get("wheelchair_accessible", True))

        is_blocked = (u, v) in blocked_edges or (v, u) in blocked_edges or data.get("status") == "blocked"

        if is_blocked:
            color = PALETTE["blocked_red"]
            ptype = "blocked"
        elif has_elevator:
            color = PALETTE["elevator_blue"]
            ptype = "elevator"
        elif has_stairs:
            color = PALETTE["stairs_amber"]
            ptype = "stairs"
        elif has_ramp:
            color = PALETTE["accent_mint"]
            ptype = "ramp"
        elif u_floor == -1 and v_floor == -1:
            color = "#4ADE80"
            ptype = "outdoor_walkway"
        elif wheelchair_accessible:
            color = PALETTE["primary_green"]
            ptype = "accessible_corridor"
        else:
            color = PALETTE["unknown_grey"]
            ptype = "corridor"

        pathway_entry = {
            "id": f"{u}__{v}",
            "source": u,
            "destination": v,
            "source_name": u_loc.get("name", u),
            "destination_name": v_loc.get("name", v),
            "source_floor": u_floor,
            "dest_floor": v_floor,
            "source_pos": u_pos,
            "dest_pos": v_pos,
            "is_cross_floor": is_cross_floor,
            "has_elevator": has_elevator,
            "has_stairs": has_stairs,
            "has_ramp": has_ramp,
            "wheelchair_accessible": wheelchair_accessible,
            "is_blocked": is_blocked,
            "color": color,
            "pathway_type": ptype,
            "distance": float(data.get("distance", 0.0)),
            "estimated_time": float(data.get("estimated_time", 0.0)),
            "verification_status": str(data.get("verification_status", "IMAGE_DERIVED" if is_cross_floor or u_floor >= 0 else "APPROXIMATE")),
            "confidence_level": str(data.get("confidence_level", "High" if is_cross_floor else "Moderate")),
            "measurement_source": str(data.get("measurement_source", "Evacuation Route Plan Scale")),
        }
        pathways.append(pathway_entry)

    return pathways


def get_jain_3d_route_data(
    campus_map: CampusMap,
    route_finder: RouteFinder,
    start_id: str,
    dest_id: str,
    algorithm: str = "dijkstra",
    wheelchair_accessible: bool = False,
) -> Dict[str, Any]:
    """Execute authoritative Python route calculation and assemble 3D multi-floor waypoints."""
    route_res: RouteResult = route_finder.find_route(
        source=start_id,
        destination=dest_id,
        algorithm=algorithm,
        wheelchair_accessible=wheelchair_accessible,
        optimize_for="distance",
    )

    if not route_res or not route_res.success:
        return {
            "success": False,
            "error_message": route_res.error_message or "No accessible route found between selected points.",
            "path": [],
            "waypoints": [],
            "steps": [],
            "cross_floor_transitions": [],
            "total_distance": 0.0,
            "total_time": 0.0,
            "edge_count": 0,
            "is_accessible": False,
            "algorithm_used": algorithm.upper(),
        }

    path_nodes = route_res.path
    waypoints: List[Dict[str, Any]] = []

    for idx, node_id in enumerate(path_nodes):
        loc = campus_map.get_location(node_id) or {}
        floor = int(loc.get("floor", 0))
        elev_y = FLOOR_ELEVATIONS.get(floor, 0.5)

        x_pos = float(loc.get("x", 0.0))
        z_pos = float(loc.get("y", 0.0))

        waypoints.append({
            "index": idx,
            "id": node_id,
            "name": loc.get("name", node_id),
            "floor": floor,
            "x": round(x_pos, 2),
            "y": round(elev_y + 0.35, 2),
            "z": round(z_pos, 2),
        })

    steps_data: List[Dict[str, Any]] = []
    for step in route_res.steps:
        u_loc = campus_map.get_location(step.from_id) or {}
        v_loc = campus_map.get_location(step.to_id) or {}
        bearing_deg, cardinal = compute_bearing_and_cardinal(u_loc, v_loc)
        orient_ref = f"Head {cardinal} ({bearing_deg:.0f}°)" if bearing_deg is not None else ""
        steps_data.append({
            "step_number": step.step_number,
            "from_id": step.from_id,
            "to_id": step.to_id,
            "from_name": step.from_name,
            "to_name": step.to_name,
            "from_floor": step.from_floor,
            "to_floor": step.to_floor,
            "distance": round(step.distance, 1),
            "estimated_time": round(step.estimated_time, 1),
            "wheelchair_accessible": step.wheelchair_accessible,
            "has_stairs": step.has_stairs,
            "has_ramp": step.has_ramp,
            "has_elevator": step.has_elevator,
            "instruction": step.instruction,
            "heading_deg": bearing_deg,
            "cardinal_direction": cardinal,
            "orientation_reference": orient_ref,
        })

    transitions: List[Dict[str, Any]] = []
    for step in route_res.steps:
        if step.from_floor != step.to_floor:
            conn_type = "Elevator" if step.has_elevator else "Stairway" if step.has_stairs else "Vertical Ramp"
            transitions.append({
                "from_floor": step.from_floor,
                "to_floor": step.to_floor,
                "connector_type": conn_type,
                "from_name": step.from_name,
                "to_name": step.to_name,
                "wheelchair_accessible": step.wheelchair_accessible,
                "instruction": step.instruction,
            })

    return {
        "success": True,
        "error_message": None,
        "path": path_nodes,
        "waypoints": waypoints,
        "steps": steps_data,
        "cross_floor_transitions": transitions,
        "total_distance": round(route_res.total_distance, 1),
        "total_time": round(route_res.total_time, 1),
        "edge_count": route_res.edge_count,
        "is_accessible": route_res.is_accessible,
        "algorithm_used": algorithm.upper(),
    }


def get_jain_multi_route_comparison(
    campus_map: CampusMap,
    route_finder: RouteFinder,
    start_id: str,
    dest_id: str,
    wheelchair_accessible: bool = False,
) -> Dict[str, Any]:
    """Calculate and compare multiple route alternatives (Dijkstra, BFS, Alternative Detour) between two points."""
    routes: Dict[str, Any] = {}

    # 1. Primary Dijkstra Route (Shortest Distance)
    dijkstra_res = route_finder.find_route(
        source=start_id,
        destination=dest_id,
        algorithm="dijkstra",
        wheelchair_accessible=wheelchair_accessible,
        optimize_for="distance",
    )

    # 2. BFS Route (Fewest Steps/Hops)
    bfs_res = route_finder.find_route(
        source=start_id,
        destination=dest_id,
        algorithm="bfs",
        wheelchair_accessible=wheelchair_accessible,
    )

    # 3. Penalty Alternative Route (Detour)
    alternatives = route_finder.find_alternative_routes(
        source=start_id,
        destination=dest_id,
        max_alternatives=1,
        wheelchair_accessible=wheelchair_accessible,
    )
    alt_res = alternatives[0] if alternatives else None

    def package_summary(r: Optional[RouteResult], label: str, rationale: str) -> Optional[Dict[str, Any]]:
        if not r or not r.success:
            return None
        has_elev = any(s.has_elevator for s in r.steps)
        has_stairs = any(s.has_stairs for s in r.steps)
        trans_count = sum(1 for s in r.steps if s.from_floor != s.to_floor)
        return {
            "label": label,
            "rationale": rationale,
            "total_distance": round(r.total_distance, 1),
            "total_time": round(r.total_time, 1),
            "edge_count": r.edge_count,
            "floor_transitions": trans_count,
            "has_elevator": has_elev,
            "has_stairs": has_stairs,
            "is_accessible": r.is_accessible,
            "path": r.path,
        }

    routes["dijkstra"] = package_summary(
        dijkstra_res,
        "Dijkstra (Shortest Distance)",
        "Optimizes total physical pathway distance; best overall walking path.",
    )
    routes["bfs"] = package_summary(
        bfs_res,
        "BFS (Fewest Pathway Hops)",
        "Minimizes the number of corridor and facility transitions.",
    )
    if alt_res:
        routes["alternative"] = package_summary(
            alt_res,
            "Detour Alternative",
            "Alternative trajectory bypassing key segments of the primary path.",
        )

    return routes


def build_jain_digital_twin_payload(
    campus_map: CampusMap,
    route_finder: Optional[RouteFinder] = None,
    obstacle_manager: Optional[ObstacleManager] = None,
    start_id: Optional[str] = None,
    dest_id: Optional[str] = None,
    algorithm: str = "dijkstra",
    wheelchair_accessible: bool = False,
    selected_location_id: Optional[str] = None,
    view_mode: str = "all_floors",
    navigation_session: Optional[Any] = None,
    reduced_motion: bool = False,
    focus_target_id: Optional[str] = None,
    explicit_focus: bool = False,
    live_nav_state: Optional[Dict[str, Any]] = None,
    fpp_config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Assemble complete consolidated JSON payload for JAIN Global Campus and FET 5-Floor Twin."""
    from modules.campus_expansion import load_campus_expansion_bundle

    exp_bundle = (campus_map._raw_data or {}).get("expansion")
    if exp_bundle:
        buildings = (campus_map._raw_data or {}).get("buildings", [])
        roads_data = exp_bundle.get("roads", [])
        zones_data = exp_bundle.get("zones", [])
        water_features = exp_bundle.get("water_features", [])
    else:
        bundle = load_campus_expansion_bundle()
        raw_blds = (campus_map._raw_data or {}).get("buildings")
        buildings = raw_blds if raw_blds and len(raw_blds) >= 11 else bundle["buildings"].get("buildings", [])
        roads_data = bundle["pathways"].get("roads", [])
        zones_data = bundle["boundaries"].get("zones", [])
        water_features = bundle["landmarks"].get("water_features", [])

    locations = get_jain_3d_locations_data(campus_map)
    pathways = get_jain_3d_pathways_data(campus_map, obstacle_manager)

    active_route: Optional[Dict[str, Any]] = None
    route_comparison: Optional[Dict[str, Any]] = None
    if route_finder and start_id and dest_id and start_id != dest_id:
        active_route = get_jain_3d_route_data(
            campus_map=campus_map,
            route_finder=route_finder,
            start_id=start_id,
            dest_id=dest_id,
            algorithm=algorithm,
            wheelchair_accessible=wheelchair_accessible,
        )
        route_comparison = get_jain_multi_route_comparison(
            campus_map=campus_map,
            route_finder=route_finder,
            start_id=start_id,
            dest_id=dest_id,
            wheelchair_accessible=wheelchair_accessible,
        )

    active_obstacles: List[Dict[str, Any]] = []
    if obstacle_manager:
        try:
            active_obstacles = obstacle_manager.get_active_obstacles()
        except Exception:
            active_obstacles = []

    nav_session_dict = None
    if navigation_session and hasattr(navigation_session, "to_dict"):
        nav_session_dict = navigation_session.to_dict()

    live_nav_payload: Optional[Dict[str, Any]] = None
    if isinstance(live_nav_state, dict):
        live_nav_payload = dict(live_nav_state)
        fix_obj = live_nav_payload.get("fix")
        if isinstance(fix_obj, dict):
            fix_copy = dict(fix_obj)
            fix_fl = int(fix_copy.get("floor", -1))
            fix_copy["x"] = fix_copy.get("campus_x", fix_copy.get("x"))
            fix_copy["y"] = fix_copy.get("campus_z", fix_copy.get("y"))
            fix_copy["simulated"] = bool(fix_copy.get("is_simulated", fix_copy.get("simulated", False)))
            fix_copy["y_elev"] = float(FLOOR_ELEVATIONS.get(fix_fl, 0.5))
            live_nav_payload["fix"] = fix_copy

    fpp_cfg = fpp_config if isinstance(fpp_config, dict) else {}
    fpp_plan = build_first_person_route_plan(
        campus_map=campus_map,
        active_route=active_route,
        floor_elevations=FLOOR_ELEVATIONS,
        auto_enter_fpp=bool(fpp_cfg.get("auto_enter_fpp", False)),
        initial_camera_mode=str(fpp_cfg.get("initial_camera_mode", "overview")),
        walkthrough_state=str(fpp_cfg.get("walkthrough_state", "READY_TO_WALK")),
        position_mode=str(fpp_cfg.get("position_mode", "SIMULATED_WALKTHROUGH")),
        reduced_motion=bool(reduced_motion),
    )

    payload = {
        "metadata": {
            "name": "JAIN Global Campus 3D Digital Twin",
            "institution": "JAIN (Deemed-to-be University) - Faculty of Engineering & Technology",
            "location": "Jakkasandra Post, Kanakapura Road, Ramanagara District, Karnataka, India - 562112",
            "floors_count": 5,
            "palette": PALETTE,
            "floor_elevations": {str(k): v for k, v in FLOOR_ELEVATIONS.items()},
        },
        "config": {
            "initial_view_mode": view_mode,
            "selected_location_id": selected_location_id,
            "focus_target_id": focus_target_id or selected_location_id,
            "explicit_focus": bool(explicit_focus),
            "has_active_route": bool(active_route and active_route.get("success")),
            "has_live_navigation": bool(live_nav_payload and (live_nav_payload.get("active") or live_nav_payload.get("fix"))),
            "has_first_person_nav": bool(fpp_plan.get("enabled")),
            "reduced_motion": bool(reduced_motion),
        },
        "buildings": buildings,
        "roads": roads_data,
        "zones": zones_data,
        "water_features": water_features,
        "locations": locations,
        "pathways": pathways,
        "active_route": active_route,
        "route_comparison": route_comparison,
        "active_obstacles": active_obstacles,
        "navigation_session": nav_session_dict,
        "live_navigation": live_nav_payload,
        "first_person_navigation": fpp_plan,
        "architecture": get_phase18_architecture_spec(campus_map),
    }

    return payload


def render_jain_digital_twin_html(payload: Dict[str, Any], height: int = 760) -> str:
    """Generate self-contained Three.js HTML/CSS/JS application embedding the JAIN Global Campus Digital Twin."""
    serialized_data = json.dumps(payload, ensure_ascii=False)

    html_code = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>JAIN Global Campus 3D Digital Twin</title>
  <style>
    * {{
      box-sizing: border-box;
      margin: 0;
      padding: 0;
      user-select: none;
    }}
    body, html {{
      width: 100%;
      height: 100%;
      overflow: hidden;
      background-color: #07130F;
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
      color: #F8FAFC;
    }}
    #viewport-container {{
      position: relative;
      width: 100%;
      height: 100%;
      background: radial-gradient(circle at 50% 30%, #0e2a20 0%, #07130F 100%);
    }}
    canvas#webgl-canvas {{
      display: block;
      width: 100%;
      height: 100%;
      outline: none;
      touch-action: none;
    }}
    /* Top HUD Controls - Compact & Responsive Toolbar */
    .hud-bar-top {{
      position: absolute;
      top: 10px;
      left: 10px;
      right: 10px;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 6px;
      pointer-events: none;
      z-index: 10;
    }}
    .hud-group {{
      display: inline-flex;
      flex-wrap: wrap;
      max-width: 100%;
      align-items: center;
      gap: 3px;
      background: rgba(13, 31, 24, 0.94);
      border: 1px solid rgba(53, 217, 154, 0.35);
      border-radius: 8px;
      padding: 3px 6px;
      backdrop-filter: blur(10px);
      box-shadow: 0 4px 14px rgba(0, 0, 0, 0.45);
      pointer-events: auto;
    }}
    .hud-title {{
      font-size: 10.5px;
      font-weight: 700;
      color: #35D99A;
      margin-right: 2px;
      display: inline-flex;
      align-items: center;
      gap: 3px;
      letter-spacing: 0.2px;
    }}
    .hud-btn {{
      background: rgba(22, 163, 106, 0.18);
      border: 1px solid rgba(53, 217, 154, 0.28);
      color: #F8FAFC;
      border-radius: 5px;
      padding: 3px 7px;
      font-size: 10.5px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.18s ease;
      display: inline-flex;
      align-items: center;
      gap: 3px;
      white-space: nowrap;
    }}
    .hud-btn:hover {{
      background: rgba(53, 217, 154, 0.4);
      border-color: #35D99A;
      transform: translateY(-1px);
    }}
    .hud-btn.active {{
      background: #16A36A;
      color: #FFFFFF;
      border-color: #35D99A;
      box-shadow: 0 0 8px rgba(53, 217, 154, 0.5);
    }}
    /* Location Inspector Drawer */
    #location-card {{
      position: absolute;
      top: 146px;
      right: 14px;
      bottom: auto;
      left: auto;
      width: 272px;
      max-width: calc(100% - 28px);
      max-height: calc(100% - 220px);
      overflow-y: auto;
      background: rgba(13, 31, 24, 0.94);
      border: 1px solid rgba(53, 217, 154, 0.4);
      border-radius: 12px;
      padding: 11px 13px;
      backdrop-filter: blur(12px);
      box-shadow: 0 8px 32px rgba(0, 0, 0, 0.6);
      z-index: 15;
      transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
      transform: translateY(0);
      opacity: 1;
    }}
    .canteen-audit-pill {{
      position: absolute;
      left: 14px;
      bottom: 14px;
      background: rgba(9, 26, 20, 0.9);
      border: 1px solid rgba(245, 185, 66, 0.65);
      color: #FDE68A;
      border-radius: 8px;
      padding: 5px 10px;
      font-size: 11px;
      font-weight: 700;
      z-index: 12;
      display: none;
      backdrop-filter: blur(8px);
      pointer-events: none;
    }}
    #location-card.hidden {{
      transform: translateY(20px);
      opacity: 0;
      pointer-events: none;
    }}
    .card-header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      margin-bottom: 6px;
      border-bottom: 1px solid rgba(53, 217, 154, 0.2);
      padding-bottom: 5px;
    }}
    .card-title {{
      font-size: 13px;
      font-weight: 700;
      color: #F8FAFC;
      line-height: 1.3;
    }}
    .card-badge {{
      display: inline-block;
      font-size: 10px;
      font-weight: 700;
      padding: 2px 6px;
      border-radius: 4px;
      text-transform: uppercase;
      background: rgba(53, 217, 154, 0.2);
      color: #35D99A;
    }}
    .card-close {{
      background: none;
      border: none;
      color: #9CAFA5;
      font-size: 16px;
      cursor: pointer;
      padding: 0 4px;
      line-height: 1;
    }}
    .card-close:hover {{
      color: #F8FAFC;
    }}
    .card-row {{
      display: flex;
      justify-content: space-between;
      font-size: 11px;
      margin-bottom: 4px;
      color: #9CAFA5;
    }}
    .card-row .val {{
      font-weight: 600;
      color: #F8FAFC;
      text-align: right;
    }}
    .amenities-list {{
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
      margin-top: 6px;
    }}
    .amenity-tag {{
      background: rgba(53, 217, 154, 0.15);
      border: 1px solid rgba(53, 217, 154, 0.3);
      color: #A7F3D0;
      font-size: 9px;
      padding: 2px 6px;
      border-radius: 4px;
    }}
    .card-action-btn {{
      width: 100%;
      margin-top: 8px;
      background: #16A36A;
      color: #FFFFFF;
      border: 1px solid #35D99A;
      border-radius: 6px;
      padding: 6px 0;
      font-size: 11px;
      font-weight: 700;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 5px;
      transition: background 0.2s ease;
    }}
    .card-action-btn:hover {{
      background: #35D99A;
      color: #07130F;
    }}
    /* Legend */
    .hud-legend {{
      position: absolute;
      bottom: 16px;
      right: 16px;
      background: rgba(13, 31, 24, 0.9);
      border: 1px solid rgba(53, 217, 154, 0.25);
      border-radius: 10px;
      padding: 8px 12px;
      backdrop-filter: blur(10px);
      box-shadow: 0 4px 16px rgba(0, 0, 0, 0.4);
      z-index: 10;
      display: flex;
      flex-direction: column;
      gap: 4px;
      font-size: 10px;
      color: #9CAFA5;
    }}
    .legend-item {{
      display: flex;
      align-items: center;
      gap: 6px;
      cursor: pointer;
      transition: opacity 0.18s ease;
    }}
    .legend-item.layer-off {{
      opacity: 0.38;
      text-decoration: line-through;
    }}
    .legend-item:hover span {{
      color: #F8FAFC;
    }}
    .legend-dot {{
      width: 9px;
      height: 9px;
      border-radius: 2px;
      flex-shrink: 0;
    }}
    #hover-tooltip {{
      position: absolute;
      display: none;
      background: rgba(7, 19, 15, 0.95);
      border: 1px solid #35D99A;
      color: #F8FAFC;
      padding: 4px 8px;
      font-size: 11px;
      font-weight: 600;
      border-radius: 6px;
      pointer-events: none;
      z-index: 20;
      box-shadow: 0 4px 12px rgba(0, 0, 0, 0.5);
      transform: translate(-50%, -120%);
      white-space: nowrap;
    }}
    /* Phase 15: Real-Time Interactive Navigation HUD Panel */
    .nav-live-hud {{
      position: absolute;
      bottom: 24px;
      left: 20px;
      width: 340px;
      max-width: calc(100% - 40px);
      background: rgba(7, 19, 15, 0.94);
      backdrop-filter: blur(14px);
      -webkit-backdrop-filter: blur(14px);
      border: 1px solid #16A36A;
      box-shadow: 0 10px 32px rgba(0, 0, 0, 0.65), 0 0 16px rgba(53, 217, 154, 0.25);
      border-radius: 12px;
      padding: 14px 16px;
      z-index: 25;
      font-family: inherit;
      color: #F8FAFC;
      transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
    }}
    .nav-live-hud.hidden {{
      display: none;
    }}
    .nav-hud-header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 8px;
    }}
    .nav-hud-badge {{
      font-size: 10px;
      font-weight: 800;
      letter-spacing: 0.8px;
      text-transform: uppercase;
      padding: 3px 8px;
      border-radius: 6px;
      background: rgba(53, 217, 154, 0.2);
      color: #35D99A;
      border: 1px solid rgba(53, 217, 154, 0.4);
    }}
    .nav-hud-badge.arrived {{
      background: rgba(16, 185, 129, 0.3);
      color: #10B981;
      border-color: #10B981;
    }}
    .nav-hud-badge.rerouting {{
      background: rgba(248, 113, 113, 0.25);
      color: #F87171;
      border-color: #F87171;
    }}
    .nav-hud-metric {{
      font-size: 11px;
      color: #A7F3D0;
      font-weight: 600;
    }}
    .nav-hud-instruction {{
      display: flex;
      align-items: flex-start;
      gap: 10px;
      margin-bottom: 10px;
      line-height: 1.4;
    }}
    .nav-hud-icon {{
      font-size: 20px;
      line-height: 1;
    }}
    .nav-hud-text {{
      font-size: 12.5px;
      font-weight: 600;
      color: #F8FAFC;
    }}
    .nav-transition-meta {{
      font-size: 10.5px;
      color: #A7F3D0;
      background: rgba(18, 40, 32, 0.92);
      border: 1px solid rgba(53, 217, 154, 0.28);
      border-radius: 6px;
      padding: 4px 8px;
      margin-bottom: 8px;
      line-height: 1.35;
      display: none;
    }}
    .nav-hud-progress-bg {{
      width: 100%;
      height: 5px;
      background: rgba(255, 255, 255, 0.1);
      border-radius: 3px;
      overflow: hidden;
      margin-bottom: 10px;
    }}
    .nav-hud-progress-fill {{
      height: 100%;
      background: linear-gradient(90deg, #16A36A, #35D99A);
      transition: width 0.3s ease;
    }}
    .nav-hud-footer {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 11px;
      color: #9CAFA5;
    }}
    .nav-hud-controls {{
      display: flex;
      gap: 6px;
    }}
    .nav-ctrl-btn {{
      background: rgba(255, 255, 255, 0.08);
      border: 1px solid rgba(255, 255, 255, 0.15);
      color: #F8FAFC;
      border-radius: 6px;
      padding: 4px 8px;
      font-size: 12px;
      cursor: pointer;
      transition: background 0.2s;
    }}
    .nav-ctrl-btn:hover {{
      background: rgba(53, 217, 154, 0.3);
      border-color: #35D99A;
    }}
    .nav-ctrl-btn.active {{
      background: #16A36A;
      border-color: #35D99A;
      color: #FFFFFF;
    }}
    #explode-slider-wrap {{
      align-items: center;
      gap: 7px;
      font-size: 10.5px;
      color: #A7F3D0;
      padding: 3px 9px;
      flex-shrink: 0;
    }}
    #explode-slider-wrap input[type="range"] {{
      width: 84px;
      accent-color: #35D99A;
      cursor: pointer;
    }}
    .card-action-row {{
      display: flex;
      gap: 6px;
      margin-top: 6px;
    }}
    .card-action-btn-secondary {{
      flex: 1;
      background: rgba(22, 163, 106, 0.18);
      color: #A7F3D0;
      border: 1px solid rgba(53, 217, 154, 0.35);
      border-radius: 6px;
      padding: 5px 4px;
      font-size: 10px;
      font-weight: 700;
      cursor: pointer;
    }}
    .card-action-btn-secondary:hover {{
      background: rgba(53, 217, 154, 0.3);
      color: #FFFFFF;
    }}
    .card-feedback {{
      font-size: 10px;
      color: #35D99A;
      margin-top: 5px;
      display: none;
    }}
    @media (max-width: 768px) {{
      .hud-bar-top {{
        top: 6px;
        left: 6px;
        right: 6px;
        gap: 4px;
        flex-wrap: nowrap;
        overflow-x: auto;
        justify-content: flex-start;
        pointer-events: auto;
        scrollbar-width: none;
        padding-bottom: 2px;
      }}
      .hud-bar-top::-webkit-scrollbar {{
        display: none;
      }}
      .hud-group {{
        flex-shrink: 0;
        padding: 3px 5px;
        gap: 3px;
      }}
      .hud-title {{
        display: none;
      }}
      .hud-btn {{
        font-size: 10px;
        padding: 5px 7px;
        min-height: 28px;
      }}
      .hud-legend {{
        bottom: auto;
        top: 46px;
        right: 6px;
        padding: 5px 8px;
        font-size: 9px;
        gap: 2px;
        max-width: 138px;
      }}
      .nav-live-hud {{
        left: 8px;
        right: 8px;
        bottom: 8px;
        width: auto;
        max-width: none;
        padding: 10px 12px;
      }}
      .nav-hud-text {{
        font-size: 11.5px;
      }}
      #location-card {{
        top: 48px;
        left: 8px;
        right: 8px;
        bottom: auto;
        width: auto;
        max-width: none;
        max-height: calc(100% - 215px);
        overflow-y: auto;
        z-index: 25;
      }}
    }}
    @media (max-width: 480px) {{
      .hud-legend {{
        display: none;
      }}
    }}
    #webgl-fallback {{
      display: none;
      position: absolute;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
      background: #122820;
      border: 1px solid #F87171;
      border-radius: 14px;
      padding: 24px;
      text-align: center;
      max-width: 420px;
      color: #F8FAFC;
      z-index: 100;
    }}
    body.fpp-ui-active #group-cameras {{
      display: none;
    }}
    body.fpp-ui-immersive .hud-legend {{
      display: none;
    }}
    @media (max-width: 768px) {{
      body.fpp-ui-active .hud-bar-top {{
        display: none;
      }}
    }}
/*__FIRST_PERSON_CSS__*/
  </style>
</head>
<body>
  <div id="viewport-container">
    <canvas id="webgl-canvas"></canvas>

    <!-- Top HUD Controls - Compact & Intuitive Toolbar -->
    <div class="hud-bar-top">
      <!-- Campus Area -->
      <div class="hud-group">
        <span class="hud-title">🏛️ Area:</span>
        <button class="hud-btn active" id="btn-mode-all" title="View Entire Campus Grounds & Buildings">All Campus</button>
        <button class="hud-btn" id="btn-mode-outdoor" title="View Outdoor Pathways & Sports Complex">Outdoor</button>
        <button class="hud-btn" id="btn-mode-fet" title="Focus exclusively on the 5-Floor FET Building">FET Building</button>
      </div>

      <!-- Floor Selection -->
      <div class="hud-group" id="group-floors">
        <span class="hud-title">🏢 Floor:</span>
        <button class="hud-btn active" id="btn-fl-all" title="View All Floors Stacked">All</button>
        <button class="hud-btn" id="btn-fl-exploded" title="Exploded Multi-Floor View">💥 Exploded</button>
        <button class="hud-btn" id="btn-fl-0" title="Ground Floor (Level 0)">G</button>
        <button class="hud-btn" id="btn-fl-1" title="First Floor (Level 1)">1F</button>
        <button class="hud-btn" id="btn-fl-2" title="Second Floor (Level 2)">2F</button>
        <button class="hud-btn" id="btn-fl-3" title="Third Floor (Level 3)">3F</button>
        <button class="hud-btn" id="btn-fl-4" title="Fourth Floor (Level 4)">4F</button>
      </div>

      <!-- Camera Controls -->
      <div class="hud-group" id="group-cameras">
        <span class="hud-title">📐 Camera:</span>
        <button class="hud-btn active" id="btn-cam-overview" title="Complete JAIN Global Campus Overview">Overview</button>
        <button class="hud-btn" id="btn-cam-iso" title="FET Isometric Building View">Iso</button>
        <button class="hud-btn" id="btn-cam-top" title="Top-Down Campus Map View">Top</button>
        <button class="hud-btn" id="btn-cam-front" title="Front Architectural Elevation">Front</button>
        <button class="hud-btn" id="btn-cam-side" title="Side Campus Elevation">Side</button>
        <button class="hud-btn" id="btn-cam-fet" title="Focus on Main 5-Floor FET Building">FET</button>
        <button class="hud-btn" id="btn-cam-hostel" title="Focus on Student Residential Hostels">Hostel</button>
        <button class="hud-btn" id="btn-cam-playground" title="Focus on Sports Playground & Courts">Playground</button>
        <button class="hud-btn" id="btn-cam-canteen" title="Focus on SBMJCE Dining Hall / Canteen Exterior">Canteen</button>
        <button class="hud-btn" id="btn-cam-canteen-entrance" title="Inspect Canteen Double Entrance Doors & 1:14 Schematic Ramp">Canteen Entry</button>
        <button class="hud-btn" id="btn-cam-canteen-interior" title="Inspect Canteen Cutaway Interior, Tables & Serving Counter">Canteen Interior</button>
        <button class="hud-btn" id="btn-cam-canteen-dining" title="Focus on Canteen Dining Area & Seating Aisles">Dining</button>
        <button class="hud-btn" id="btn-cam-canteen-counter" title="Focus on Canteen Food Serving Counter & Kitchen Bay">Counter</button>
        <button class="hud-btn" id="btn-cam-selected" title="Focus Camera on Selected Facility">Selected</button>
        <button class="hud-btn" id="btn-cam-fpp" title="First-Person Walking Perspective (1.68 m Eye Height)">👁️ First Person</button>
        <button class="hud-btn" id="btn-cam-tpp" title="Third-Person Chasing Camera">🧍 Third Person</button>
        <button class="hud-btn" id="btn-cam-follow-user" title="Follow Confirmed Live User Position">📍 Follow User</button>
        <button class="hud-btn" id="btn-cam-follow-route" title="Follow Active Navigation Route">🧭 Follow Route</button>
        <button class="hud-btn" id="btn-cam-dest" title="Focus Route Destination">🎯 Dest View</button>
        <button class="hud-btn" id="btn-cam-free" title="Free Manual Orbit Camera">🖐️ Free Cam</button>
        <button class="hud-btn" id="btn-cam-rotate" title="Toggle Smooth Campus Auto-Rotation">🔄 Rotate</button>
        <button class="hud-btn" id="btn-cam-fit" title="Fit Entire Campus Inside Frame">📐 Fit</button>
        <button class="hud-btn" id="btn-cam-reset" title="Reset View">Reset</button>
      </div>

      <!-- Display Options, Doors & Lighting Modes -->
      <div class="hud-group">
        <button class="hud-btn active" id="btn-labels-toggle" title="Intelligent Room Labels (Smart LOD / Off)">🏷️ Labels</button>
        <button class="hud-btn active" id="btn-anim-toggle" title="Play / Pause Route Traversal">⏯️ Route</button>
        <button class="hud-btn" id="btn-view-cutaway" title="Toggle Cutaway Interior Corridor Mode">🏢 Cutaway</button>
        <button class="hud-btn" id="btn-canteen-cutaway" title="Toggle Canteen Cutaway Roof (Reveal Interior)">🍽️ Canteen Cutaway</button>
        <button class="hud-btn" id="btn-doors-toggle" title="Animate Doors Open / Closed">🚪 Doors</button>
      </div>
      <div class="hud-group" id="group-lighting">
        <span class="hud-title">☀️ Light:</span>
        <button class="hud-btn lighting-preset-btn" id="btn-light-morning" data-lighting="morning" title="Morning Daylight Lighting">Morning</button>
        <button class="hud-btn lighting-preset-btn active" id="btn-light-afternoon" data-lighting="afternoon" title="Crisp Afternoon Lighting">Afternoon</button>
        <button class="hud-btn lighting-preset-btn" id="btn-light-evening" data-lighting="evening" title="Warm Evening Campus Lighting">Evening</button>
      </div>

      <!-- Exploded Vertical Separation Control (Inline Flex Group inside HUD Bar) -->
      <div class="hud-group" id="explode-slider-wrap" style="display:none;">
        <span>💥 Gap:</span>
        <input type="range" id="explode-gap-slider" min="8" max="24" step="1" value="14" title="Adjust vertical floor separation">
        <span id="explode-gap-val" style="font-weight:700; color:#35D99A;">14m</span>
      </div>
    </div>

    <!-- Location Inspector Drawer -->
    <div id="location-card" class="hidden">
      <div class="card-header">
        <div>
          <span class="card-badge" id="card-badge">Level 0</span>
          <div class="card-title" id="card-title">Facility Name</div>
        </div>
        <button class="card-close" id="card-close" title="Close Panel">✕</button>
      </div>
      <div class="card-row">
        <span>Location ID:</span>
        <span class="val" id="card-id">LOC_ID</span>
      </div>
      <div class="card-row">
        <span>Building:</span>
        <span class="val" id="card-building">FET Engineering</span>
      </div>
      <div class="card-row">
        <span>Category:</span>
        <span class="val" id="card-category">Research Lab</span>
      </div>
      <div class="card-row">
        <span>Wheelchair Access:</span>
        <span class="val" id="card-access" style="color: #35D99A;">Step-Free Accessible</span>
      </div>
      <div class="card-row">
        <span>Verification:</span>
        <span class="val" id="card-verif">IMAGE_DERIVED</span>
      </div>
      <div class="card-row">
        <span>Connected Paths:</span>
        <span class="val" id="card-connections">3 routes</span>
      </div>
      <div style="margin-top: 6px; font-size: 10px; color: #9CAFA5; font-weight: 600;">Verified Amenities & Features:</div>
      <div class="amenities-list" id="card-amenities"></div>
      <div style="margin-top: 6px; font-size: 10px; color: #9CAFA5; font-weight: 600;">Nearby Campus Facilities:</div>
      <div class="amenities-list" id="card-nearby"></div>
      <div class="card-action-row">
        <button class="card-action-btn-secondary" id="btn-card-origin">🚩 Mark Origin</button>
        <button class="card-action-btn-secondary" id="btn-card-dest">🎯 Mark Dest</button>
      </div>
      <div class="card-feedback" id="card-feedback"></div>
      <button class="card-action-btn" id="btn-focus-room">🎯 Focus on Room</button>
    </div>

    <!-- 3D Legend & Layer Toggles -->
    <div class="hud-legend">
      <div style="font-weight: 700; color: #35D99A; margin-bottom: 2px;">Campus Layers:</div>
      <div class="legend-item" id="toggle-layer-stepfree"><div class="legend-dot" style="background: #16A36A;"></div><span>Step-Free Pathway</span></div>
      <div class="legend-item" id="toggle-layer-ramp"><div class="legend-dot" style="background: #35D99A;"></div><span>ADA Access Ramp</span></div>
      <div class="legend-item" id="toggle-layer-elevator"><div class="legend-dot" style="background: #60A5FA;"></div><span>Elevator Core (0F-4F)</span></div>
      <div class="legend-item" id="toggle-layer-stairs"><div class="legend-dot" style="background: #F5B942;"></div><span>Cardinal Stairwells</span></div>
      <div class="legend-item" id="toggle-layer-blocked"><div class="legend-dot" style="background: #F87171;"></div><span>Verified Barrier</span></div>
      <div class="legend-item" id="legend-route" style="display: none;"><div class="legend-dot" style="background: #F59E0B;"></div><span>Active Trajectory</span></div>
    </div>

    <!-- Real-Time Interactive Navigation HUD Panel -->
    <div id="nav-live-card" class="nav-live-hud hidden">
      <div class="nav-hud-header">
        <span class="nav-hud-badge" id="nav-hud-state">NAVIGATING</span>
        <span class="nav-hud-metric" id="nav-hud-dist">Remaining: 0 m</span>
      </div>
      <div class="nav-hud-instruction" id="nav-hud-instruction">
        <span class="nav-hud-icon" id="nav-hud-icon">🧭</span>
        <span class="nav-hud-text" id="nav-hud-text">Starting navigation...</span>
      </div>
      <div class="nav-transition-meta" id="nav-transition-meta"></div>
      <div class="nav-hud-progress-bg">
        <div class="nav-hud-progress-fill" id="nav-hud-progress" style="width: 0%;"></div>
      </div>
      <div class="nav-hud-footer">
        <span id="nav-hud-step-count">Step 1 of 5</span>
        <div class="nav-hud-controls">
          <button class="nav-ctrl-btn" id="nav-btn-prev" title="Previous Step">⏮️</button>
          <button class="nav-ctrl-btn" id="nav-btn-playpause" title="Pause / Resume">⏸️</button>
          <button class="nav-ctrl-btn" id="nav-btn-next" title="Next Step">⏭️</button>
          <button class="nav-ctrl-btn" id="nav-btn-restart" title="Restart Navigation">🔄</button>
          <button class="nav-ctrl-btn" id="nav-btn-speed" title="Playback Speed">1x</button>
          <button class="nav-ctrl-btn" id="nav-btn-follow" title="Follow Avatar Camera">📷</button>
        </div>
      </div>
    </div>

<!--__FIRST_PERSON_HUD__-->

    <div id="canteen-audit-pill" class="canteen-audit-pill">🍽️ Canteen Interior: APPROXIMATE · 1:14 Ramp &amp; Doors: UNVERIFIED Physical Audit</div>
    <div id="hover-tooltip"></div>

    <div id="webgl-fallback">
      <h3>⚠️ WebGL Hardware Acceleration Required</h3>
      <p>Your browser environment could not initialize 3D WebGL. Please ensure hardware acceleration is enabled or use the 2D Schematic Campus Map.</p>
    </div>
  </div>

  <!-- Three.js r128 & OrbitControls -->
  <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js"></script>

  <script>
    (function() {{
      const DATA = {serialized_data};

      function isWebGLAvailable() {{
        try {{
          const canvas = document.createElement('canvas');
          return !!(window.WebGLRenderingContext && (canvas.getContext('webgl') || canvas.getContext('experimental-webgl')));
        }} catch (e) {{
          return false;
        }}
      }}

      if (!isWebGLAvailable() || typeof THREE === 'undefined') {{
        document.getElementById('webgl-fallback').style.display = 'block';
        return;
      }}

      const container = document.getElementById('viewport-container');
      const canvas = document.getElementById('webgl-canvas');
      const isReducedMotion = !!(DATA.config && DATA.config.reduced_motion);

      function getViewportAspect() {{
        return Math.max(0.35, (container.clientWidth || 800) / Math.max(1, container.clientHeight || 600));
      }}

      function getFramedCamPos(basePos, targetVec) {{
        const aspect = getViewportAspect();
        // Pull camera smoothly back on portrait / narrow viewports so full FET building & portico stay framed
        const portraitScale = aspect < 1.0 ? Math.min(2.15, 1.05 / Math.max(0.44, aspect)) : (aspect < 1.35 ? 1.12 : 1.0);
        const offset = basePos.clone().sub(targetVec).multiplyScalar(portraitScale);
        return targetVec.clone().add(offset);
      }}

      // 1. Scene, Camera, and Renderer Setup
      const scene = new THREE.Scene();
      scene.background = new THREE.Color(0x1D3B50);
      scene.fog = new THREE.FogExp2(0x1D3B50, 0.00175);

      const defaultTarget = new THREE.Vector3(24, 4, -8);
      const defaultBaseCam = new THREE.Vector3(28, 152, 206);
      const fetTargetVec = new THREE.Vector3(0, 11, 2);
      const fetBaseCamVec = new THREE.Vector3(68, 52, 82);
      const camera = new THREE.PerspectiveCamera(45, getViewportAspect(), 0.5, 2200);
      camera.position.copy(getFramedCamPos(defaultBaseCam, defaultTarget));

      let renderer;
      try {{
        renderer = new THREE.WebGLRenderer({{
          canvas: canvas,
          antialias: true,
          alpha: false,
          powerPreference: 'high-performance'
        }});
      }} catch (webglErr) {{
        container.innerHTML = '<div style="display:flex;flex-direction:column;align-items:center;justify-content:center;height:100%;padding:32px;text-align:center;color:#F8FAFC;background:#07130F;border:1px solid rgba(245,185,66,0.4);border-radius:12px;"><div style="font-size:2rem;margin-bottom:10px;">⚠️</div><div style="font-weight:700;font-size:1.1rem;margin-bottom:8px;">3D WebGL Rendering Unavailable</div><div style="color:#9CAFA5;font-size:0.88rem;max-width:460px;">Your browser or GPU environment disabled WebGL context creation. Switch to the interactive 2D Architectural Campus Map for full floor-by-floor navigation.</div></div>';
        throw webglErr;
      }}
      renderer.setSize(container.clientWidth, container.clientHeight);
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.12;
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFSoftShadowMap;

      const controls = new THREE.OrbitControls(camera, renderer.domElement);
      controls.enableDamping = !isReducedMotion;
      controls.dampingFactor = 0.06;
      controls.maxPolarAngle = Math.PI * 0.485;
      controls.minDistance = 16;
      controls.maxDistance = 460;
      controls.enablePan = true;
      controls.touches = {{ ONE: THREE.TOUCH.ROTATE, TWO: THREE.TOUCH.DOLLY_PAN }};
      controls.target.copy(defaultTarget);

      // Restrained Natural Architectural Daylight Rig
      const hemiLight = new THREE.HemisphereLight(0xE0F2FE, 0x1B3B24, 0.94);
      scene.add(hemiLight);

      const ambientLight = new THREE.AmbientLight(0xDCECE2, 0.52);
      scene.add(ambientLight);

      const sunLight = new THREE.DirectionalLight(0xFFFDF9, 1.34);
      sunLight.position.set(115, 195, 110);
      sunLight.castShadow = true;
      sunLight.shadow.mapSize.width = 2048;
      sunLight.shadow.mapSize.height = 2048;
      sunLight.shadow.camera.near = 10;
      sunLight.shadow.camera.far = 480;
      sunLight.shadow.camera.left = -165;
      sunLight.shadow.camera.right = 165;
      sunLight.shadow.camera.top = 165;
      sunLight.shadow.camera.bottom = -165;
      sunLight.shadow.bias = -0.0004;
      scene.add(sunLight);

      const blueFill = new THREE.DirectionalLight(0x93C5FD, 0.42);
      blueFill.position.set(-120, 88, -120);
      scene.add(blueFill);

      // Groups for Layer & View Control
      const outdoorGroup = new THREE.Group();
      const fetBuildingGroup = new THREE.Group();
      const fetFloorGroups = [new THREE.Group(), new THREE.Group(), new THREE.Group(), new THREE.Group(), new THREE.Group()];
      const exteriorCurtainWalls = []; // for cutaway mode
      const verticalConnectorsGroup = new THREE.Group();
      const labelsGroup = new THREE.Group();
      const routeGroup = new THREE.Group();
      const furnitureGroup = new THREE.Group();
      const guideRodsGroup = new THREE.Group();
      const selectionHaloGroup = new THREE.Group();

      scene.add(outdoorGroup);
      scene.add(fetBuildingGroup);
      fetFloorGroups.forEach(fg => fetBuildingGroup.add(fg));
      fetBuildingGroup.add(verticalConnectorsGroup);
      fetBuildingGroup.add(furnitureGroup);
      fetBuildingGroup.add(guideRodsGroup);
      scene.add(labelsGroup);
      scene.add(routeGroup);
      scene.add(selectionHaloGroup);

      // 2. Material Palette (Coordinated Architectural PBR Colors & Multi-Tint Glass)
      const concreteMat = new THREE.MeshStandardMaterial({{ color: 0xDCE3E8, roughness: 0.72, metalness: 0.06 }});
      const slabMat = new THREE.MeshStandardMaterial({{ color: 0xCED7DF, roughness: 0.64, metalness: 0.10 }});
      const upperSlabMat = new THREE.MeshStandardMaterial({{ color: 0xD6DEE5, roughness: 0.62, metalness: 0.12 }});
      let fetRoofTrim = null;
      const corridorRingMat = new THREE.MeshStandardMaterial({{ color: 0x7A8784, roughness: 0.56, metalness: 0.10 }});
      const wallPartitionMat = new THREE.MeshStandardMaterial({{ color: 0x5B7A72, roughness: 0.55, metalness: 0.14, transparent: true, opacity: 0.88 }});
      const glassCurtainMat = new THREE.MeshPhysicalMaterial({{ color: 0x3E98CF, roughness: 0.08, metalness: 0.22, clearcoat: 1.0, clearcoatRoughness: 0.06, reflectivity: 0.94, transparent: true, opacity: 0.33, depthWrite: false }});
      const glassCurtainNeutralMat = new THREE.MeshPhysicalMaterial({{ color: 0xB8C7D6, roughness: 0.09, metalness: 0.24, clearcoat: 1.0, clearcoatRoughness: 0.07, reflectivity: 0.92, transparent: true, opacity: 0.42, depthWrite: false }});
      const glassCurtainGreenMat = new THREE.MeshPhysicalMaterial({{ color: 0x70C5A9, roughness: 0.09, metalness: 0.18, clearcoat: 1.0, clearcoatRoughness: 0.07, reflectivity: 0.90, transparent: true, opacity: 0.38, depthWrite: false }});
      const mullionMat = new THREE.MeshStandardMaterial({{ color: 0x263240, roughness: 0.34, metalness: 0.80 }});
      const parapetMat = new THREE.MeshStandardMaterial({{ color: 0x3F4B58, roughness: 0.66, metalness: 0.18 }});
      const academicWhiteMat = new THREE.MeshStandardMaterial({{ color: 0xECEFF3, roughness: 0.72, metalness: 0.06 }});
      const academicBlueMat = new THREE.MeshStandardMaterial({{ color: 0x4A6B88, roughness: 0.56, metalness: 0.16 }});
      const adminStoneMat = new THREE.MeshStandardMaterial({{ color: 0xEDE8DE, roughness: 0.76, metalness: 0.04 }});
      const adminGreyMat = new THREE.MeshStandardMaterial({{ color: 0x6A7785, roughness: 0.68, metalness: 0.10 }});
      const hangarMetalMat = new THREE.MeshStandardMaterial({{ color: 0xCBD5E1, roughness: 0.44, metalness: 0.42 }});
      const waterMat = new THREE.MeshPhysicalMaterial({{ color: 0x0EA5E9, roughness: 0.08, metalness: 0.15, clearcoat: 1.0, clearcoatRoughness: 0.05, transparent: true, opacity: 0.84 }});
      const turfMat = new THREE.MeshStandardMaterial({{ color: 0x226136, roughness: 0.94 }});
      const pitchMat = new THREE.MeshStandardMaterial({{ color: 0xC4A274, roughness: 0.88 }});
      const trackMat = new THREE.MeshStandardMaterial({{ color: 0x9E4739, roughness: 0.82 }});
      const woodMat = new THREE.MeshStandardMaterial({{ color: 0x8F5A38, roughness: 0.62 }});
      const metalTechMat = new THREE.MeshStandardMaterial({{ color: 0x1E293B, roughness: 0.35, metalness: 0.8 }});
      const deskMat = new THREE.MeshStandardMaterial({{ color: 0x64748B, roughness: 0.52 }});
      const monitorMat = new THREE.MeshStandardMaterial({{ color: 0x0284C7, emissive: 0x0284C7, emissiveIntensity: 0.55 }});

      // 3. Outdoor Campus Landscape (Realistic Lawn Terrain, Roads, Gardens & Pond)
      const terrainGeo = new THREE.PlaneGeometry(540, 540);
      const terrainMat = new THREE.MeshStandardMaterial({{ color: 0x1B4026, roughness: 0.94 }});
      const terrainMesh = new THREE.Mesh(terrainGeo, terrainMat);
      terrainMesh.rotation.x = -Math.PI / 2;
      terrainMesh.position.set(22, -0.15, -4);
      terrainMesh.receiveShadow = true;
      outdoorGroup.add(terrainMesh);

      const courtSurfaceMat = new THREE.MeshStandardMaterial({{ color: 0xB55835, roughness: 0.84 }});
      const terracottaRoofMat = new THREE.MeshStandardMaterial({{ color: 0xB86A4D, roughness: 0.70, metalness: 0.06 }});
      const hostelWallMat = new THREE.MeshStandardMaterial({{ color: 0xE3D4BE, roughness: 0.78, metalness: 0.04 }});
      const hostelOchreMat = new THREE.MeshStandardMaterial({{ color: 0xCFA663, roughness: 0.72, metalness: 0.06 }});
      const hostelTrimWhiteMat = new THREE.MeshStandardMaterial({{ color: 0xF2ECE1, roughness: 0.74, metalness: 0.04 }});
      const windowGlowMat = new THREE.MeshPhysicalMaterial({{ color: 0xB8C7D6, emissive: 0x334155, emissiveIntensity: 0.14, roughness: 0.12, metalness: 0.25, clearcoat: 0.9 }});

      // Campus Zones & Landscaped Gardens (South Parkland, North Recreation Lawn, Central Quad)
      (DATA.zones || []).forEach(zn => {{
        const poly = zn.polygon || [];
        if (poly.length < 4) return;
        const xs = poly.map(p => p[0]);
        const zs = poly.map(p => p[1]);
        const minX = Math.min(...xs), maxX = Math.max(...xs);
        const minZ = Math.min(...zs), maxZ = Math.max(...zs);
        const w = maxX - minX, d = maxZ - minZ;
        const cx = (minX + maxX) / 2, cz = (minZ + maxZ) / 2;
        const isGreen = zn.layer === 'gardens_open_spaces';
        const isQuad = String(zn.id || '').includes('QUAD');
        const zMat = new THREE.MeshStandardMaterial({{
          color: isQuad ? 0x2F5E3C : (isGreen ? 0x255934 : 0x263438),
          roughness: 0.92,
          transparent: true,
          opacity: isGreen ? 0.88 : 0.42
        }});
        const zMesh = new THREE.Mesh(new THREE.PlaneGeometry(w, d), zMat);
        zMesh.rotation.x = -Math.PI / 2;
        zMesh.position.set(cx, -0.06, cz);
        zMesh.receiveShadow = true;
        outdoorGroup.add(zMesh);
      }});

      // Central Quad Decorative Stone Promenade Paving Pad (between Entrance Ave & FET Steps)
      const quadPlazaMat = new THREE.MeshStandardMaterial({{ color: 0x6E7875, roughness: 0.82 }});
      const quadPlaza = new THREE.Mesh(new THREE.PlaneGeometry(34, 24), quadPlazaMat);
      quadPlaza.rotation.x = -Math.PI / 2;
      quadPlaza.position.set(22, -0.02, 54);
      quadPlaza.receiveShadow = true;
      outdoorGroup.add(quadPlaza);

      // Water Features (South Retention Pond with stone coping & crystal reflective water)
      (DATA.water_features || []).forEach(wf => {{
        if (String(wf.id || '').includes('POOL')) return;
        const rimGeo = new THREE.PlaneGeometry((wf.width || 24) + 3.5, (wf.depth || 16) + 3.5);
        const rimMesh = new THREE.Mesh(rimGeo, adminGreyMat);
        rimMesh.rotation.x = -Math.PI / 2;
        rimMesh.position.set(wf.center_x || -34, -0.01, wf.center_z || 98);
        outdoorGroup.add(rimMesh);

        const pondMesh = new THREE.Mesh(new THREE.PlaneGeometry(wf.width || 24, wf.depth || 16), waterMat);
        pondMesh.rotation.x = -Math.PI / 2;
        pondMesh.position.set(wf.center_x || -34, 0.04, wf.center_z || 98);
        outdoorGroup.add(pondMesh);
      }});

      // Realistic Road Hierarchy: Main Dark Asphalt, Secondary Lighter Asphalt, Footpaths & Kerbs
      const roadMainMat = new THREE.MeshStandardMaterial({{ color: 0x1D2328, roughness: 0.86, metalness: 0.04 }});
      const roadSecondaryMat = new THREE.MeshStandardMaterial({{ color: 0x2E3640, roughness: 0.84, metalness: 0.05 }});
      const roadMat = roadMainMat;
      const footpathMat = new THREE.MeshStandardMaterial({{ color: 0x8F999D, roughness: 0.80, metalness: 0.04 }});
      const curbMat = new THREE.MeshStandardMaterial({{ color: 0x7A838E, roughness: 0.78 }});
      const stripeMat = new THREE.MeshBasicMaterial({{ color: 0xE2E8F0 }});
      const edgeLineMat = new THREE.MeshBasicMaterial({{ color: 0xCBD5E1, transparent: true, opacity: 0.72 }});

      (DATA.roads || []).forEach(rd => {{
        const pts = rd.points || [];
        const rw = rd.width_m || 5.0;
        const rtype = String(rd.road_type || 'campus_road');
        const isMainRoad = (rtype === 'highway' || rtype === 'arterial' || rtype === 'campus_avenue');
        const activeRoadMat = isMainRoad ? roadMainMat : roadSecondaryMat;
        for (let i = 0; i < pts.length - 1; i++) {{
          const [x1, z1] = pts[i];
          const [x2, z2] = pts[i + 1];
          const segLen = Math.hypot(x2 - x1, z2 - z1);
          if (segLen < 0.5) continue;
          const ang = Math.atan2(x2 - x1, z2 - z1);
          const mx = (x1 + x2) / 2, mz = (z1 + z2) / 2;

          // Concrete roadside footpaths flanking major campus avenues
          if (isMainRoad) {{
            const sidewalkMesh = new THREE.Mesh(new THREE.PlaneGeometry(rw + 3.0, segLen + rw * 0.45), footpathMat);
            sidewalkMesh.rotation.x = -Math.PI / 2;
            sidewalkMesh.rotation.z = -ang;
            sidewalkMesh.position.set(mx, 0.004, mz);
            sidewalkMesh.receiveShadow = true;
            outdoorGroup.add(sidewalkMesh);
          }}

          const curbMesh = new THREE.Mesh(new THREE.PlaneGeometry(rw + 1.0, segLen + rw * 0.4), curbMat);
          curbMesh.rotation.x = -Math.PI / 2;
          curbMesh.rotation.z = -ang;
          curbMesh.position.set(mx, 0.010, mz);
          curbMesh.receiveShadow = true;
          outdoorGroup.add(curbMesh);

          const segMesh = new THREE.Mesh(new THREE.PlaneGeometry(rw, segLen + rw * 0.3), activeRoadMat);
          segMesh.rotation.x = -Math.PI / 2;
          segMesh.rotation.z = -ang;
          segMesh.position.set(mx, 0.018, mz);
          segMesh.receiveShadow = true;
          outdoorGroup.add(segMesh);

          // Crisp subtle edge shoulder lines on main arterial/highway roads
          if (isMainRoad) {{
            const perpX = Math.cos(ang), perpZ = -Math.sin(ang);
            [-rw * 0.44, rw * 0.44].forEach(latOff => {{
              const sLine = new THREE.Mesh(new THREE.PlaneGeometry(0.14, segLen), edgeLineMat);
              sLine.rotation.x = -Math.PI / 2;
              sLine.rotation.z = -ang;
              sLine.position.set(mx + perpX * latOff, 0.024, mz + perpZ * latOff);
              outdoorGroup.add(sLine);
            }});
          }}

          const dashCount = Math.max(1, Math.floor(segLen / 10));
          for (let d = 0; d < dashCount; d++) {{
            const t = (d + 0.5) / dashCount;
            const dash = new THREE.Mesh(new THREE.PlaneGeometry(isMainRoad ? 0.30 : 0.22, Math.min(4.0, segLen / dashCount * 0.44)), stripeMat);
            dash.rotation.x = -Math.PI / 2;
            dash.rotation.z = -ang;
            dash.position.set(x1 + (x2 - x1) * t, 0.028, z1 + (z2 - z1) * t);
            outdoorGroup.add(dash);
          }}
        }}
      }});

      // Subtle White Directional Road Arrows along NH-948 & Main Entrance Avenue
      const arrowBarGeo = new THREE.PlaneGeometry(0.24, 1.8);
      [
        [20, 128, 0], [20, 102, 0], [20, 74, 0],
        [-20, 150, Math.PI / 2], [60, 150, -Math.PI / 2]
      ].forEach(([ax, az, arot]) => {{
        const stem = new THREE.Mesh(arrowBarGeo, edgeLineMat);
        stem.rotation.x = -Math.PI / 2;
        stem.rotation.z = arot;
        stem.position.set(ax, 0.030, az);
        const head = new THREE.Mesh(new THREE.ConeGeometry(0.45, 0.9, 3), edgeLineMat);
        head.rotation.x = -Math.PI / 2;
        head.rotation.z = arot;
        head.position.set(ax - Math.sin(arot) * 1.1, 0.031, az - Math.cos(arot) * 1.1);
        outdoorGroup.add(stem, head);
      }});

      // Central Sports Playground Plaza & North Twin Clay Courts
      function buildCourtPlaza(cx, cz, w, d, twin) {{
        const g = new THREE.Group();
        g.position.set(cx, 0, cz);
        const pad = new THREE.Mesh(new THREE.BoxGeometry(w, 0.22, d), curbMat);
        pad.position.y = 0.11;
        pad.receiveShadow = true;
        g.add(pad);
        if (twin) {{
          [-w * 0.25, w * 0.25].forEach(ox => {{
            const c = new THREE.Mesh(new THREE.PlaneGeometry(w * 0.42, d * 0.82), courtSurfaceMat);
            c.rotation.x = -Math.PI / 2;
            c.position.set(ox, 0.24, 0);
            g.add(c);
          }});
        }} else {{
          const c = new THREE.Mesh(new THREE.PlaneGeometry(w * 0.88, d * 0.82), courtSurfaceMat);
          c.rotation.x = -Math.PI / 2;
          c.position.y = 0.24;
          g.add(c);
          const lineMesh = new THREE.Mesh(new THREE.RingGeometry(2.6, 2.9, 24), stripeMat);
          lineMesh.rotation.x = -Math.PI / 2;
          lineMesh.position.y = 0.25;
          g.add(lineMesh);
          const courtBorder = new THREE.Mesh(new THREE.PlaneGeometry(w * 0.88, 0.16), stripeMat);
          courtBorder.rotation.x = -Math.PI / 2;
          courtBorder.position.y = 0.25;
          g.add(courtBorder);
          [[-w * 0.46, -d * 0.46], [w * 0.46, -d * 0.46], [-w * 0.46, d * 0.46], [w * 0.46, d * 0.46]].forEach(([px, pz]) => {{
            const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.22, 8.5, 8), mullionMat);
            pole.position.set(px, 4.25, pz);
            g.add(pole);
          }});
        }}
        outdoorGroup.add(g);
      }}
      buildCourtPlaza(65, -5, 32, 20, false);
      buildCourtPlaza(56, -56, 22, 16, true);

      // Zebra Crosswalks at Main Gate (20, 145), Quad Ave (20, 92), FET East Crossing (48, 22) & Canteen South (65, 36)
      const zebraStripeMat = new THREE.MeshBasicMaterial({{ color: 0xF8FAFC }});
      for (let zx = 13; zx <= 27; zx += 1.75) {{
        const zebra = new THREE.Mesh(new THREE.PlaneGeometry(0.92, 9.5), zebraStripeMat);
        zebra.rotation.x = -Math.PI / 2;
        zebra.position.set(zx, 0.032, 145);
        outdoorGroup.add(zebra);
      }}
      [
        [20, 92, 0, 5.2, 3.2],
        [48, 22, Math.PI / 2, 4.6, 2.8],
        [65, 36, 0, 4.8, 2.8]
      ].forEach(([cx, cz, crot, spanW, barLen]) => {{
        for (let off = -spanW * 0.42; off <= spanW * 0.42; off += 1.15) {{
          const bar = new THREE.Mesh(new THREE.PlaneGeometry(0.58, barLen), zebraStripeMat);
          bar.rotation.x = -Math.PI / 2;
          bar.rotation.z = crot;
          bar.position.set(cx + Math.cos(crot) * off, 0.032, cz - Math.sin(crot) * off);
          outdoorGroup.add(bar);
        }}
      }});

      const gateArchMat = new THREE.MeshStandardMaterial({{ color: 0xE6ECF0, metalness: 0.22, roughness: 0.42 }});
      const gateTrimMat = new THREE.MeshStandardMaterial({{ color: 0x263240, metalness: 0.65, roughness: 0.3 }});
      const p1 = new THREE.Mesh(new THREE.BoxGeometry(1.6, 8.2, 1.8), gateArchMat);
      p1.position.set(11.5, 4.1, 140);
      const p2 = new THREE.Mesh(new THREE.BoxGeometry(1.6, 8.2, 1.8), gateArchMat);
      p2.position.set(28.5, 4.1, 140);
      const beam = new THREE.Mesh(new THREE.BoxGeometry(20, 1.5, 2.2), gateTrimMat);
      beam.position.set(20, 8.4, 140);
      const accentBar = new THREE.Mesh(new THREE.BoxGeometry(18, 0.25, 2.3), new THREE.MeshStandardMaterial({{ color: 0x35D99A, metalness: 0.35, roughness: 0.38 }}));
      accentBar.position.set(20, 7.65, 140);
      outdoorGroup.add(p1, p2, beam, accentBar);

/*__PHASE18_ARCH_HELPERS__*/
      if (typeof proceduralEnvTex !== 'undefined') {{
        scene.environment = proceduralEnvTex;
        glassCurtainMat.envMap = proceduralEnvTex;
        glassCurtainMat.envMapIntensity = 1.38;
        glassCurtainNeutralMat.envMap = proceduralEnvTex;
        glassCurtainNeutralMat.envMapIntensity = 1.35;
        glassCurtainGreenMat.envMap = proceduralEnvTex;
        glassCurtainGreenMat.envMapIntensity = 1.32;
        waterMat.envMap = proceduralEnvTex;
        waterMat.envMapIntensity = 1.25;
      }}
      buildCampusEnvironmentInfra(outdoorGroup, stripeMat, mullionMat);

      // 4. Distinct Outdoor Campus Buildings (All 11 Aerial-Matched Structures)
      const buildingMeshes = [];
      const buildingGroupMap = {{}};
      const interactiveLocations = [];
      const locationMeshMap = {{}};

      function createBuildingTagSprite(tagText, accentHex = '#93C5FD') {{
        const c = document.createElement('canvas');
        c.width = 360;
        c.height = 76;
        const ctx = c.getContext('2d');
        ctx.fillStyle = 'rgba(7, 19, 15, 0.88)';
        ctx.strokeStyle = accentHex;
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.roundRect(6, 6, 348, 64, 14);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = '#F8FAFC';
        ctx.font = 'bold 24px -apple-system, BlinkMacSystemFont, sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(tagText, 180, 39);
        const tex = new THREE.CanvasTexture(c);
        const sp = new THREE.Sprite(new THREE.SpriteMaterial({{ map: tex, transparent: true, depthWrite: false }}));
        sp.scale.set(22.0, 4.6, 1);
        return sp;
      }}

      (DATA.buildings || []).forEach(bld => {{
        if (bld.id === 'BLD_FET') return;

        const bGroup = new THREE.Group();
        bGroup.position.set(bld.center_x, 0, bld.center_z);

        if (bld.id === 'BLD_COLOSSEUM') {{
          const baseCyl = new THREE.Mesh(new THREE.CylinderGeometry(19, 20, 9.5, 32), academicWhiteMat);
          baseCyl.scale.set(1.12, 1.0, 0.82);
          baseCyl.position.y = 4.75;
          baseCyl.castShadow = true;
          bGroup.add(baseCyl);

          const basePlinth = new THREE.Mesh(new THREE.CylinderGeometry(20.4, 20.6, 1.2, 32), adminGreyMat);
          basePlinth.scale.set(1.12, 1.0, 0.82);
          basePlinth.position.y = 0.6;
          bGroup.add(basePlinth);

          for (let i = 0; i < 16; i++) {{
            const angle = (i / 16) * Math.PI * 2;
            const pil = new THREE.Mesh(new THREE.CylinderGeometry(0.52, 0.56, 10.5, 10), academicWhiteMat);
            pil.position.set(Math.cos(angle) * 21.8, 5.25, Math.sin(angle) * 16.0);
            bGroup.add(pil);
          }}
          const dome = new THREE.Mesh(new THREE.SphereGeometry(17.5, 24, 12, 0, Math.PI * 2, 0, Math.PI * 0.36), academicBlueMat);
          dome.scale.set(1.12, 1.0, 0.82);
          dome.position.y = 8.6;
          bGroup.add(dome);

          const oculus = new THREE.Mesh(new THREE.CylinderGeometry(6.2, 7.4, 1.1, 20), glassCurtainNeutralMat);
          oculus.position.y = 14.3;
          bGroup.add(oculus);

        }} else if (bld.id === 'BLD_AQUATICS') {{
          const poolDeck = new THREE.Mesh(new THREE.BoxGeometry(38, 0.9, 24), academicWhiteMat);
          poolDeck.position.y = 0.45;
          poolDeck.receiveShadow = true;
          bGroup.add(poolDeck);

          const water = new THREE.Mesh(new THREE.PlaneGeometry(31, 16), waterMat);
          water.rotation.x = -Math.PI / 2;
          water.position.y = 0.94;
          bGroup.add(water);

          for (let lane = -6; lane <= 6; lane += 2) {{
            const lmesh = new THREE.Mesh(new THREE.PlaneGeometry(29.5, 0.14), stripeMat);
            lmesh.rotation.x = -Math.PI / 2;
            lmesh.position.set(0, 0.96, lane);
            bGroup.add(lmesh);
          }}
          for (let sb = -6; sb <= 6; sb += 2) {{
            const block = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.55, 0.7), academicBlueMat);
            block.position.set(-16.0, 1.15, sb);
            bGroup.add(block);
          }}
          const canopy = new THREE.Mesh(new THREE.BoxGeometry(10, 4.5, 22), glassCurtainMat);
          canopy.position.set(-15, 3.0, 0);
          bGroup.add(canopy);
          [-9.5, 0, 9.5].forEach(az => {{
            const rib = new THREE.Mesh(new THREE.BoxGeometry(10.4, 0.35, 0.42), academicWhiteMat);
            rib.position.set(-15, 5.25, az);
            bGroup.add(rib);
          }});

        }} else if (bld.id === 'BLD_CRICKET') {{
          const track = new THREE.Mesh(new THREE.CylinderGeometry(28.5, 28.5, 0.18, 40), trackMat);
          track.scale.set(1.0, 1.0, 0.84);
          track.position.y = 0.09;
          track.receiveShadow = true;
          bGroup.add(track);

          const turf = new THREE.Mesh(new THREE.CylinderGeometry(25.5, 25.5, 0.24, 40), turfMat);
          turf.scale.set(1.0, 1.0, 0.84);
          turf.position.y = 0.16;
          turf.receiveShadow = true;
          bGroup.add(turf);

          const pitch = new THREE.Mesh(new THREE.PlaneGeometry(16, 2.8), pitchMat);
          pitch.rotation.x = -Math.PI / 2;
          pitch.position.y = 0.30;
          bGroup.add(pitch);

          const rope = new THREE.Mesh(new THREE.TorusGeometry(24.0, 0.22, 8, 44), stripeMat);
          rope.rotation.x = Math.PI / 2;
          rope.scale.set(1.0, 0.84, 1.0);
          rope.position.y = 0.32;
          bGroup.add(rope);

          const stand = new THREE.Mesh(new THREE.BoxGeometry(18, 4.2, 5.5), adminGreyMat);
          stand.position.set(0, 2.1, -25.5);
          const standRoof = new THREE.Mesh(new THREE.BoxGeometry(19.2, 0.5, 6.6), academicWhiteMat);
          standRoof.position.set(0, 5.4, -25.5);
          const pavilionAccent = new THREE.Mesh(new THREE.BoxGeometry(19.4, 0.28, 6.8), academicBlueMat);
          pavilionAccent.position.set(0, 5.75, -25.5);
          bGroup.add(stand, standRoof, pavilionAccent);

        }} else if (bld.id === 'BLD_DINING') {{
          buildCanteenComplex(bld, bGroup);
        }} else if (bld.id === 'BLD_HOSTELS') {{
          // Twin Symmetrical Courtyard Hostels: Warm Beige, Soft Terracotta, Muted Ochre & White
          [-11.5, 11.5].forEach((ox) => {{
            const wingGroup = new THREE.Group();
            wingGroup.position.set(ox, 0, 0);

            const westBar = new THREE.Mesh(new THREE.BoxGeometry(5.5, 14.5, 34), hostelWallMat);
            westBar.position.set(-5.8, 7.25, 0);
            westBar.castShadow = true;
            const eastBar = new THREE.Mesh(new THREE.BoxGeometry(5.5, 14.5, 34), hostelWallMat);
            eastBar.position.set(5.8, 7.25, 0);
            eastBar.castShadow = true;
            const northBridge = new THREE.Mesh(new THREE.BoxGeometry(17.1, 14.5, 5.5), hostelWallMat);
            northBridge.position.set(0, 7.25, -14.2);
            northBridge.castShadow = true;
            const southBridge = new THREE.Mesh(new THREE.BoxGeometry(17.1, 14.5, 5.5), hostelWallMat);
            southBridge.position.set(0, 7.25, 14.2);
            southBridge.castShadow = true;
            const corniceTrim = new THREE.Mesh(new THREE.BoxGeometry(17.8, 0.42, 34.8), hostelTrimWhiteMat);
            corniceTrim.position.y = 14.65;
            const roofTrim = new THREE.Mesh(new THREE.BoxGeometry(18.2, 0.85, 35.2), terracottaRoofMat);
            roofTrim.position.y = 15.25;
            const courtYard = new THREE.Mesh(new THREE.PlaneGeometry(6.2, 22.0), turfMat);
            courtYard.rotation.x = -Math.PI / 2;
            courtYard.position.y = 0.08;

            for (let fl = 1; fl <= 3; fl++) {{
              const band = new THREE.Mesh(new THREE.BoxGeometry(17.3, 0.35, 34.2), hostelOchreMat);
              band.position.y = fl * 3.6 - 0.35;
              const winBand = new THREE.Mesh(new THREE.BoxGeometry(17.45, 0.55, 34.35), windowGlowMat);
              winBand.position.y = fl * 3.6 + 0.15;
              wingGroup.add(band, winBand);
            }}
            wingGroup.add(westBar, eastBar, northBridge, southBridge, corniceTrim, roofTrim, courtYard);
            bGroup.add(wingGroup);
          }});

        }} else if (bld.id === 'BLD_ADMIN') {{
          const aBase = new THREE.Mesh(new THREE.BoxGeometry(28.8, 1.0, 20.8), adminGreyMat);
          aBase.position.y = 0.5;
          const aBody = new THREE.Mesh(new THREE.BoxGeometry(28, 9.5, 20), adminStoneMat);
          aBody.position.y = 4.75;
          aBody.castShadow = true;
          const aCornice = new THREE.Mesh(new THREE.BoxGeometry(28.8, 0.6, 20.8), adminGreyMat);
          aCornice.position.y = 9.75;
          bGroup.add(aBase, aBody, aCornice);

          const porticoRoof = new THREE.Mesh(new THREE.BoxGeometry(14, 1.1, 6.5), parapetMat);
          porticoRoof.position.set(0, 9.8, 11.2);
          bGroup.add(porticoRoof);

          [-5, -1.7, 1.7, 5].forEach(px => {{
            const col = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.45, 9.5, 12), adminStoneMat);
            col.position.set(px, 4.75, 13.0);
            bGroup.add(col);
          }});

        }} else if (bld.id === 'BLD_EAST_ACADEMIC') {{
          // East Academic Complex: Warm White + Muted Steel Blue + Glass Skybridge
          const mainWing = new THREE.Mesh(new THREE.BoxGeometry(12, 12, 34), academicWhiteMat);
          mainWing.position.set(-14, 6, 0);
          mainWing.castShadow = true;
          const mainCrown = new THREE.Mesh(new THREE.BoxGeometry(12.4, 0.65, 34.4), academicBlueMat);
          mainCrown.position.set(-14, 12.2, 0);
          const hallWing = new THREE.Mesh(new THREE.BoxGeometry(24, 10.5, 26), concreteMat);
          hallWing.position.set(8, 5.25, 0);
          hallWing.castShadow = true;
          const linkBridge = new THREE.Mesh(new THREE.BoxGeometry(16, 9, 10), glassCurtainMat);
          linkBridge.position.set(-2, 4.5, 0);
          const eastRoof = new THREE.Mesh(new THREE.BoxGeometry(24.8, 0.75, 26.8), academicBlueMat);
          eastRoof.position.set(8, 10.8, 0);
          bGroup.add(mainWing, mainCrown, hallWing, linkBridge, eastRoof);

        }} else if (bld.id === 'BLD_AEROSPACE') {{
          const hangarCyl = new THREE.Mesh(new THREE.CylinderGeometry(11, 11, 26, 20, 1, false, 0, Math.PI), hangarMetalMat);
          hangarCyl.rotation.z = Math.PI / 2;
          hangarCyl.position.y = 0.2;
          const archBand = new THREE.Mesh(new THREE.CylinderGeometry(11.15, 11.15, 3.2, 20, 1, false, 0, Math.PI), academicBlueMat);
          archBand.rotation.z = Math.PI / 2;
          archBand.position.y = 0.2;
          bGroup.add(hangarCyl, archBand);

          const apron = new THREE.Mesh(new THREE.PlaneGeometry(28, 14), roadSecondaryMat);
          apron.rotation.x = -Math.PI / 2;
          apron.position.set(0, 0.04, 12);
          bGroup.add(apron);

        }} else if (bld.id === 'BLD_HOSTEL_NORTH') {{
          [-17, 0, 17].forEach(ox => {{
            const blk = new THREE.Mesh(new THREE.BoxGeometry(14, 10, 14), hostelWallMat);
            blk.position.set(ox, 5, 0);
            blk.castShadow = true;
            const eave = new THREE.Mesh(new THREE.BoxGeometry(14.8, 0.45, 14.8), hostelTrimWhiteMat);
            eave.position.set(ox, 10.1, 0);
            const roof = new THREE.Mesh(new THREE.BoxGeometry(15.2, 1.15, 15.2), terracottaRoofMat);
            roof.position.set(ox, 10.8, 0);
            bGroup.add(blk, eave, roof);
          }});

        }} else if (bld.id === 'BLD_WEST_SUBSTATION') {{
          const yard = new THREE.Mesh(new THREE.BoxGeometry(16, 0.4, 14), curbMat);
          yard.position.y = 0.2;
          const xformer = new THREE.Mesh(new THREE.BoxGeometry(8, 3.8, 6), adminGreyMat);
          xformer.position.y = 2.1;
          bGroup.add(yard, xformer);

        }} else {{
          const generic = new THREE.Mesh(new THREE.BoxGeometry(bld.width || 24, bld.height || 8, bld.depth || 20), academicWhiteMat);
          generic.position.y = (bld.height || 8) / 2;
          bGroup.add(generic);
        }}

        bGroup.userData = {{ buildingData: bld }};
        bGroup.traverse(obj => {{
          obj.userData.parentBuildingGroup = bGroup;
        }});

        enhanceSecondaryBuildings(bld, bGroup);

        // Rooftop Building Tag Sprite
        const roofTag = createBuildingTagSprite(bld.short_label || bld.name, bld.category === 'residential' ? '#FBBF24' : (bld.category === 'dining' ? '#FB923C' : '#35D99A'));
        roofTag.position.set(0, (bld.height || 10) + 5.5, 0);
        bGroup.add(roofTag);

        outdoorGroup.add(bGroup);
        buildingMeshes.push(bGroup);
        buildingGroupMap[bld.id] = bGroup;
      }});

      // FET Central Rooftop Tag + Playground Tag
      const fetTag = createBuildingTagSprite('FET 5-Floor Engineering', '#35D99A');
      fetTag.position.set(0, 33.5, 0);
      fetBuildingGroup.add(fetTag);

      const playTag = createBuildingTagSprite('Sports Playground Plaza', '#FB923C');
      playTag.position.set(65, 6.5, -5);
      outdoorGroup.add(playTag);

      // Multi-Species Instanced Trees Along Pathways, Avenues, Pond & Open Spaces (Zero Pathway Obstruction)
      const treeCap = 190;
      const trunkGeo = new THREE.CylinderGeometry(0.24, 0.42, 3.4, 8);
      const trunkMat = new THREE.MeshStandardMaterial({{ color: 0x5C3D28, roughness: 0.90 }});

      // Archetype A: Broadleaf Two-Tier Canopy Trees (deep forest olive green)
      const broadLowerGeo = new THREE.SphereGeometry(2.15, 10, 8);
      const broadUpperGeo = new THREE.SphereGeometry(1.45, 9, 7);
      const broadMat = new THREE.MeshStandardMaterial({{ color: 0x225E35, roughness: 0.86 }});

      // Archetype B: Slender Columnar / Cypress Boulevard Trees
      const cypressConeGeo = new THREE.ConeGeometry(1.45, 5.2, 9);
      const cypressMat = new THREE.MeshStandardMaterial({{ color: 0x1A4D2B, roughness: 0.88 }});

      // Archetype C: Dappled Light-Sage Ornamental Umbrella Plaza Trees
      const plazaCrownGeo = new THREE.SphereGeometry(2.3, 10, 8);
      const plazaMat = new THREE.MeshStandardMaterial({{ color: 0x377A49, roughness: 0.84 }});

      const broadCandidates = [];
      const cypressCandidates = [];
      const plazaCandidates = [];

      // Avenue & Highway Edge Trees (clearly offset from 10m NH-948 & 6m Entrance Avenue + footpaths)
      for (let tx = -75; tx <= 155; tx += 20) {{
        broadCandidates.push({{ x: tx, z: 137 }});
        broadCandidates.push({{ x: tx, z: 162 }});
      }}
      for (let az = 54; az <= 130; az += 14) {{
        cypressCandidates.push({{ x: 10.5, z: az }});
        cypressCandidates.push({{ x: 29.5, z: az }});
      }}
      // South Parkland & Pond Shade Grove (mixed broadleaf + plaza canopy)
      for (let gx = -68; gx <= 6; gx += 14) {{
        for (let gz = 62; gz <= 128; gz += 15) {{
          if (gx > -49 && gx < -19 && gz > 85 && gz < 113) continue;
          if ((gx + gz) % 3 === 0) plazaCandidates.push({{ x: gx, z: gz }});
          else broadCandidates.push({{ x: gx, z: gz }});
        }}
      }}
      // FET Boulevard, Hostels, Canteen & Playground Surrounding Groves
      for (let nx = -10; nx <= 96; nx += 13) {{
        broadCandidates.push({{ x: nx, z: -47 }});
        cypressCandidates.push({{ x: nx, z: -64 }});
      }}
      for (let tz = -40; tz <= 120; tz += 18) {{
        broadCandidates.push({{ x: -74, z: tz }});
        broadCandidates.push({{ x: 156, z: tz }});
      }}
      // Landscaped accent pockets beside Central Quad, Hostels & Playground outer margin
      [
        [-28, 42], [44, 42], [46, 8], [86, 42], [90, -10], [88, -32],
        [44, -24], [-42, 34], [-42, -30], [18, -42], [42, 66], [-4, 62]
      ].forEach(([px, pz], idx) => {{
        if (idx % 2 === 0) plazaCandidates.push({{ x: px, z: pz }});
        else cypressCandidates.push({{ x: px, z: pz }});
      }});

      const dummy = new THREE.Object3D();
      function spawnTreeArchetype(list, crownGeos, crownMat, yCrownOffsets, baseScale, isTall) {{
        const valid = list.filter(c => isClearForLandscaping(c.x, c.z, 2.9)).slice(0, Math.floor(treeCap / 3));
        if (!valid.length) return;
        const tInst = new THREE.InstancedMesh(trunkGeo, trunkMat, valid.length);
        tInst.castShadow = true;
        const cInsts = crownGeos.map(g => {{
          const m = new THREE.InstancedMesh(g, crownMat, valid.length);
          m.castShadow = true;
          return m;
        }});
        valid.forEach((c, i) => {{
          const sc = baseScale + ((Math.abs(Math.round(c.x * 7 + c.z * 11)) % 7) * 0.045);
          dummy.position.set(c.x, 1.7 * sc, c.z);
          dummy.rotation.set(0, ((i * 53) % 10) * 0.6, 0);
          dummy.scale.set(sc, sc, sc);
          dummy.updateMatrix();
          tInst.setMatrixAt(i, dummy.matrix);

          cInsts.forEach((ci, k) => {{
            dummy.position.set(c.x + (k === 1 ? 0.55 * sc : 0), yCrownOffsets[k] * sc, c.z + (k === 1 ? 0.35 * sc : 0));
            dummy.scale.set(isTall ? sc * 0.95 : sc * (k === 0 ? 1.05 : 0.95), isTall ? sc * 1.18 : (crownGeos.length === 1 && !isTall ? sc * 0.72 : sc), sc);
            dummy.updateMatrix();
            ci.setMatrixAt(i, dummy.matrix);
          }});
        }});
        tInst.instanceMatrix.needsUpdate = true;
        outdoorGroup.add(tInst);
        cInsts.forEach(ci => {{
          ci.instanceMatrix.needsUpdate = true;
          outdoorGroup.add(ci);
        }});
      }}

      spawnTreeArchetype(broadCandidates, [broadLowerGeo, broadUpperGeo], broadMat, [3.95, 5.15], 0.88, false);
      spawnTreeArchetype(cypressCandidates, [cypressConeGeo], cypressMat, [4.6], 0.92, true);
      spawnTreeArchetype(plazaCandidates, [plazaCrownGeo], plazaMat, [4.05], 0.86, false);

      // 5. Reconstruct FET 5-Floor Detailed Building
      function createOctagonalFloorSlab(radius, thickness) {{
        const shape = new THREE.Shape();
        const sides = 8;
        for (let i = 0; i < sides; i++) {{
          const angle = (i * 2 * Math.PI) / sides;
          const x = radius * Math.cos(angle);
          const y = radius * Math.sin(angle);
          if (i === 0) shape.moveTo(x, y);
          else shape.lineTo(x, y);
        }}
        shape.closePath();

        // Inner Amphitheater Courtyard Hole
        const hole = new THREE.Path();
        const innerRadius = radius * 0.45;
        for (let i = 0; i < sides; i++) {{
          const angle = (i * 2 * Math.PI) / sides;
          const x = innerRadius * Math.cos(angle);
          const y = innerRadius * Math.sin(angle);
          if (i === 0) hole.moveTo(x, y);
          else hole.lineTo(x, y);
        }}
        hole.closePath();
        shape.holes.push(hole);

        const extrudeSettings = {{ depth: thickness, bevelEnabled: true, bevelThickness: 0.25, bevelSize: 0.25, bevelSegments: 3 }};
        return new THREE.ExtrudeGeometry(shape, extrudeSettings);
      }}

      const slabThickness = 0.5;
      const floorElevations = [0.2, 6.2, 12.2, 18.2, 24.2];
      const floorPlateTags = ['G · Ground', '1F · Level 1', '2F · Level 2', '3F · Level 3', '4F · Level 4'];

      function createFloorTagSprite(tagText) {{
        const c = document.createElement('canvas');
        c.width = 256;
        c.height = 64;
        const ctx = c.getContext('2d');
        ctx.fillStyle = 'rgba(7, 19, 15, 0.92)';
        ctx.strokeStyle = '#35D99A';
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.roundRect(6, 6, 244, 52, 12);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = '#35D99A';
        ctx.font = 'bold 26px -apple-system, BlinkMacSystemFont, sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(tagText, 128, 33);
        const tex = new THREE.CanvasTexture(c);
        const sp = new THREE.Sprite(new THREE.SpriteMaterial({{ map: tex, transparent: true, depthWrite: false }}));
        sp.scale.set(11.0, 2.75, 1);
        return sp;
      }}

      function createCorridorRingGeometry(innerR, outerR, thickness) {{
        const shape = new THREE.Shape();
        for (let i = 0; i < 8; i++) {{
          const a = (i * 2 * Math.PI) / 8;
          if (i === 0) shape.moveTo(outerR * Math.cos(a), outerR * Math.sin(a));
          else shape.lineTo(outerR * Math.cos(a), outerR * Math.sin(a));
        }}
        shape.closePath();
        const hole = new THREE.Path();
        for (let i = 0; i < 8; i++) {{
          const a = (i * 2 * Math.PI) / 8;
          if (i === 0) hole.moveTo(innerR * Math.cos(a), innerR * Math.sin(a));
          else hole.lineTo(innerR * Math.cos(a), innerR * Math.sin(a));
        }}
        hole.closePath();
        shape.holes.push(hole);
        return new THREE.ExtrudeGeometry(shape, {{ depth: thickness, bevelEnabled: false }});
      }}

      for (let fl = 0; fl < 5; fl++) {{
        const slabGeo = createOctagonalFloorSlab(40, slabThickness);
        const slabMesh = new THREE.Mesh(slabGeo, fl === 0 ? slabMat : upperSlabMat);
        slabMesh.rotation.x = -Math.PI / 2;
        slabMesh.position.set(0, floorElevations[fl], 0);
        slabMesh.receiveShadow = true;
        fetFloorGroups[fl].add(slabMesh);

        // Crisp Octagonal Slab Edge Border & Interior Corridor Ring Walkways
        const edgePoints = [];
        for (let i = 0; i <= 8; i++) {{
          const a = ((i % 8) * 2 * Math.PI) / 8;
          edgePoints.push(new THREE.Vector3(40.15 * Math.cos(a), floorElevations[fl] + slabThickness + 0.05, 40.15 * Math.sin(a)));
        }}
        const slabBorder = new THREE.Line(
          new THREE.BufferGeometry().setFromPoints(edgePoints),
          new THREE.LineBasicMaterial({{ color: 0x35D99A, transparent: true, opacity: 0.55 }})
        );
        fetFloorGroups[fl].add(slabBorder);

        const corrGeo = createCorridorRingGeometry(19.0, 24.5, 0.08);
        const corrMesh = new THREE.Mesh(corrGeo, corridorRingMat);
        corrMesh.rotation.x = -Math.PI / 2;
        corrMesh.position.set(0, floorElevations[fl] + 0.74, 0);
        corrMesh.receiveShadow = true;
        fetFloorGroups[fl].add(corrMesh);

        // Floor Level Corner Identifier Tag (clear in both stacked & exploded views)
        const floorTag = createFloorTagSprite(floorPlateTags[fl]);
        floorTag.position.set(37.5, floorElevations[fl] + 2.8, 30.5);
        fetFloorGroups[fl].add(floorTag);

        // Elevator Lobby Portal Arch Side Piers on South Corridor Edge (leaving opening clear at -6, +19.8)
        [-8.4, -3.6].forEach(px => {{
          const pier = new THREE.Mesh(new THREE.BoxGeometry(0.45, 3.6, 0.55), mullionMat);
          pier.position.set(px, floorElevations[fl] + 1.8, 19.75);
          fetFloorGroups[fl].add(pier);
        }});

        // Exterior Curtain Walls & Mullions (8 perimeter segments)
        const wallH = 5.2;
        const outerR = 39.8;
        for (let s = 0; s < 8; s++) {{
          const a1 = (s * 2 * Math.PI) / 8;
          const a2 = ((s + 1) * 2 * Math.PI) / 8;
          const x1 = outerR * Math.cos(a1), z1 = outerR * Math.sin(a1);
          const x2 = outerR * Math.cos(a2), z2 = outerR * Math.sin(a2);

          const midX = (x1 + x2) / 2;
          const midZ = (z1 + z2) / 2;
          const len = Math.hypot(x2 - x1, z2 - z1);
          const ang = Math.atan2(x2 - x1, z2 - z1);

          // Glass Curtain Wall (blue-tinted clearcoat glass — crisp reflections without hiding interior routes)
          const cWall = new THREE.Mesh(new THREE.BoxGeometry(0.28, wallH, len), glassCurtainMat);
          cWall.position.set(midX, floorElevations[fl] + wallH / 2, midZ);
          cWall.rotation.y = ang;
          cWall.userData = {{ isCurtainWall: true }};
          fetFloorGroups[fl].add(cWall);
          exteriorCurtainWalls.push(cWall);

          // Modern White Spandrel & Charcoal Aluminum Glazing Trim
          const spandrel = new THREE.Mesh(new THREE.BoxGeometry(0.45, 0.42, len), fl === 4 ? parapetMat : upperSlabMat);
          spandrel.position.set(midX, floorElevations[fl] + 0.35, midZ);
          spandrel.rotation.y = ang;
          fetFloorGroups[fl].add(spandrel);

          // Architectural Muted Steel-Blue Louver Trim Strip between Floors
          const louverBand = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.14, len), academicBlueMat);
          louverBand.position.set(midX, floorElevations[fl] + wallH - 0.12, midZ);
          louverBand.rotation.y = ang;
          fetFloorGroups[fl].add(louverBand);

          // Structural Corner Mullion Column (leave Ground Floor South Portico center bay clear at s === 2)
          if (!(fl === 0 && s === 2)) {{
            const col = new THREE.Mesh(new THREE.BoxGeometry(0.75, wallH, 0.75), mullionMat);
            col.position.set(x1, floorElevations[fl] + wallH / 2, z1);
            fetFloorGroups[fl].add(col);
          }}
        }}

        // Stepped Architectural Stair Flights Inside This Floor Segment (aligned slab-to-slab + metallic handrails)
        if (fl < 4) {{
          const stairRailMat = new THREE.MeshStandardMaterial({{ color: 0x94A3B8, roughness: 0.28, metalness: 0.82 }});
          [{{ x: 6.0, z: 20.0, rot: 0 }}, {{ x: 0.0, z: -22.0, rot: Math.PI }}, {{ x: 22.0, z: 0.0, rot: Math.PI / 2 }}, {{ x: -22.0, z: 0.0, rot: -Math.PI / 2 }}].forEach(sp => {{
            const stairRun = new THREE.Group();
            stairRun.position.set(sp.x, floorElevations[fl] + 0.74, sp.z);
            stairRun.rotation.y = sp.rot;
            const numSteps = 8;
            const flightRise = 5.26;
            const stepRise = flightRise / numSteps;
            const stepRun = 3.2 / numSteps;
            for (let st = 0; st < numSteps; st++) {{
              const tread = new THREE.Mesh(
                new THREE.BoxGeometry(2.6, 0.22, stepRun + 0.08),
                new THREE.MeshStandardMaterial({{ color: 0xF5B942, roughness: 0.45, metalness: 0.22 }})
              );
              tread.position.set(0, st * stepRise + 0.14, -1.4 + st * stepRun);
              stairRun.add(tread);
            }}
            [-1.32, 1.32].forEach(hx => {{
              const stringer = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.14, 6.2), stairRailMat);
              stringer.position.set(hx, flightRise * 0.5 + 0.65, 0.0);
              stringer.rotation.x = -Math.atan2(flightRise, 3.2);
              stairRun.add(stringer);
            }});
            fetFloorGroups[fl].add(stairRun);
          }});
        }}

        // Ground Floor Entrance Portico & West ADA Ramp (aligned cleanly to OUT_FET_WEST_RAMP & entrance foyer)
        if (fl === 0) {{
          // Grand Entrance Portico Canopy & Entrance Plinth Steps (Modern White & Slate Trim)
          const portico = new THREE.Mesh(new THREE.BoxGeometry(18, 1.0, 11), academicWhiteMat);
          portico.position.set(0, 5.5, 38.5);
          const porticoFascia = new THREE.Mesh(new THREE.BoxGeometry(18.3, 0.34, 11.3), parapetMat);
          porticoFascia.position.set(0, 6.08, 38.5);
          fetFloorGroups[0].add(portico, porticoFascia);

          for (let ps = 0; ps < 3; ps++) {{
            const stepPlinth = new THREE.Mesh(new THREE.BoxGeometry(16 + ps * 1.4, 0.22, 4.5 + ps * 0.9), adminGreyMat);
            stepPlinth.position.set(0, 0.11 + (2 - ps) * 0.22, 42.5 + ps * 0.6);
            fetFloorGroups[0].add(stepPlinth);
          }}

          [-7.2, 7.2].forEach(cx => {{
            const col = new THREE.Mesh(new THREE.CylinderGeometry(0.6, 0.65, 5.5, 16), academicWhiteMat);
            col.position.set(cx, 2.75, 42.5);
            fetFloorGroups[0].add(col);
          }});

          // Dedicated West Accessible Entrance Ramp with Metallic ADA Handrails (passing through (-18, 22))
          const rampGeo = new THREE.BoxGeometry(4.2, 0.36, 22);
          const rampMat = new THREE.MeshStandardMaterial({{ color: 0x35D99A, roughness: 0.45, metalness: 0.12 }});
          const adaRailMat = new THREE.MeshStandardMaterial({{ color: 0xCBD5E1, roughness: 0.26, metalness: 0.85 }});
          const rampMesh = new THREE.Mesh(rampGeo, rampMat);
          rampMesh.position.set(-18.0, 0.42, 24.0);
          rampMesh.rotation.x = 0.035;
          fetFloorGroups[0].add(rampMesh);

          [-1.95, 1.95].forEach(rx => {{
            const rail = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.92, 22), adaRailMat);
            rail.position.set(-18.0 + rx, 0.92, 24.0);
            rail.rotation.x = 0.035;
            fetFloorGroups[0].add(rail);
          }});

          // Central Courtyard Concentric Amphitheater Steps (Warm Sandstone Grey)
          for (let step = 1; step <= 6; step++) {{
            const stepGeo = new THREE.CylinderGeometry(step * 2.8, step * 2.8, 0.4, 32, 1, false, 0, Math.PI);
            const stepMat = new THREE.MeshStandardMaterial({{ color: 0x7A8682, roughness: 0.72 }});
            const stepMesh = new THREE.Mesh(stepGeo, stepMat);
            stepMesh.position.set(0, 0.2 + (6 - step) * 0.32, 0);
            stepMesh.rotation.y = Math.PI / 2;
            fetFloorGroups[0].add(stepMesh);
          }}
          const stage = new THREE.Mesh(new THREE.BoxGeometry(10, 0.6, 7), woodMat);
          stage.position.set(0, 0.4, -4);
          fetFloorGroups[0].add(stage);
        }}

        // Top Roof Parapet Trim on 4th Floor
        if (fl === 4) {{
          const roofTrim = new THREE.Mesh(createOctagonalFloorSlab(40.4, 1.2), parapetMat);
          roofTrim.rotation.x = -Math.PI / 2;
          roofTrim.position.set(0, floorElevations[4] + wallH, 0);
          fetFloorGroups[4].add(roofTrim);
          fetRoofTrim = roofTrim;
        }}
      }}

      // 6. Vertical Circulation (Dynamic Height Elevator Core, Illuminated Open-Front 3D Cab & 4 Cardinal Stairwell Frames)
      let elevatorHeight = 26.0;
      const elevShaft = new THREE.Mesh(new THREE.BoxGeometry(4.8, 1.0, 4.8), new THREE.MeshStandardMaterial({{
        color: 0x60A5FA, transparent: true, opacity: 0.14, roughness: 0.12, metalness: 0.8, depthWrite: false
      }}));
      elevShaft.scale.y = elevatorHeight;
      elevShaft.position.set(-6.0, elevatorHeight / 2, 18.0);
      verticalConnectorsGroup.add(elevShaft);

      const elevCornerCols = [];
      [-2.3, 2.3].forEach(ex => {{
        [-2.3, 2.3].forEach(ez => {{
          const col = new THREE.Mesh(new THREE.BoxGeometry(0.28, 1.0, 0.28), mullionMat);
          col.scale.y = elevatorHeight;
          col.position.set(-6.0 + ex, elevatorHeight / 2, 18.0 + ez);
          verticalConnectorsGroup.add(col);
          elevCornerCols.push(col);
        }});
      }});

      const elevatorCab = new THREE.Group();
      elevatorCab.position.set(-6.0, 2.0, 18.0);
      const cabSteelMat = new THREE.MeshStandardMaterial({{ color: 0x94A3B8, roughness: 0.28, metalness: 0.72 }});
      const cabWallInnerMat = new THREE.MeshStandardMaterial({{ color: 0xCBD5E1, roughness: 0.36, metalness: 0.42 }});
      const cabWainscotMat = new THREE.MeshStandardMaterial({{ color: 0x7C4A2D, roughness: 0.5, metalness: 0.1 }});
      const cabFloorMat = new THREE.MeshStandardMaterial({{ color: 0xE2E8F0, roughness: 0.4, metalness: 0.1 }});
      const cabDoorMat = new THREE.MeshStandardMaterial({{ color: 0xCBD5E1, roughness: 0.22, metalness: 0.85 }});

      const cabFloor = new THREE.Mesh(new THREE.BoxGeometry(3.4, 0.14, 3.4), cabFloorMat);
      cabFloor.position.set(0, -1.43, 0);
      const cabCeiling = new THREE.Mesh(new THREE.BoxGeometry(3.4, 0.14, 3.4), cabWallInnerMat);
      cabCeiling.position.set(0, 1.43, 0);
      const cabLedPanel = new THREE.Mesh(
        new THREE.PlaneGeometry(2.2, 2.2),
        new THREE.MeshBasicMaterial({{ color: 0xF8FAFC }})
      );
      cabLedPanel.rotation.x = Math.PI / 2;
      cabLedPanel.position.set(0, 1.35, 0);

      const cabWallN = new THREE.Mesh(new THREE.BoxGeometry(3.4, 2.8, 0.14), cabWallInnerMat);
      cabWallN.position.set(0, 0, -1.66);
      const cabWallW = new THREE.Mesh(new THREE.BoxGeometry(0.14, 2.8, 3.4), cabWallInnerMat);
      cabWallW.position.set(-1.66, 0, 0);
      const cabWallE = new THREE.Mesh(new THREE.BoxGeometry(0.14, 2.8, 3.4), cabWallInnerMat);
      cabWallE.position.set(1.66, 0, 0);

      const cabWainscotN = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.9, 0.05), cabWainscotMat);
      cabWainscotN.position.set(0, -0.92, -1.57);
      const cabWainscotW = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.9, 3.1), cabWainscotMat);
      cabWainscotW.position.set(-1.57, -0.92, 0);
      const cabWainscotE = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.9, 3.1), cabWainscotMat);
      cabWainscotE.position.set(1.57, -0.92, 0);
      const cabRailN = new THREE.Mesh(new THREE.BoxGeometry(2.8, 0.06, 0.08), cabSteelMat);
      cabRailN.position.set(0, -0.42, -1.50);

      // Animated Bi-Parting Sliding Cabin Doors on South Corridor Face (z = +1.66 -> world z = 19.66)
      const cabDoorL = new THREE.Mesh(new THREE.BoxGeometry(0.95, 2.55, 0.07), cabDoorMat);
      cabDoorL.position.set(-0.48, -0.1, 1.66);
      const cabDoorR = new THREE.Mesh(new THREE.BoxGeometry(0.95, 2.55, 0.07), cabDoorMat);
      cabDoorR.position.set(0.48, -0.1, 1.66);
      const cabPierL = new THREE.Mesh(new THREE.BoxGeometry(0.76, 2.8, 0.14), cabWallInnerMat);
      cabPierL.position.set(-1.32, 0, 1.66);
      const cabPierR = new THREE.Mesh(new THREE.BoxGeometry(0.76, 2.8, 0.14), cabWallInnerMat);
      cabPierR.position.set(1.32, 0, 1.66);

      // Live Interior Digital Floor Display (on North wall facing South entrance) & East Side Control Panel
      const elevDispCanvas = document.createElement('canvas');
      elevDispCanvas.width = 256;
      elevDispCanvas.height = 96;
      const elevDispCtx = elevDispCanvas.getContext('2d');
      const elevDispTex = new THREE.CanvasTexture(elevDispCanvas);
      const elevDispBoard = new THREE.Mesh(
        new THREE.PlaneGeometry(1.25, 0.46),
        new THREE.MeshBasicMaterial({{ map: elevDispTex }})
      );
      elevDispBoard.position.set(0.0, 0.98, -1.55);

      const elevPanelBoard = new THREE.Mesh(
        new THREE.BoxGeometry(0.06, 1.05, 0.36),
        new THREE.MeshStandardMaterial({{ color: 0x0F172A, metalness: 0.7, roughness: 0.3 }})
      );
      elevPanelBoard.position.set(1.56, -0.1, 0.45);
      for (let b = 0; b < 5; b++) {{
        const btnGlow = new THREE.Mesh(
          new THREE.BoxGeometry(0.03, 0.08, 0.12),
          new THREE.MeshBasicMaterial({{ color: 0x38BDF8 }})
        );
        btnGlow.position.set(1.53, -0.35 + b * 0.16, 0.45);
        elevatorCab.add(btnGlow);
      }}

      let lastElevDispText = '';
      function updateElevCabDisplay(floorIdx, statusText = 'READY') {{
        const flStr = floorIdx === 0 ? 'G' : (floorIdx + 'F');
        const key = flStr + '|' + statusText;
        if (key === lastElevDispText || !elevDispCtx) return;
        lastElevDispText = key;
        elevDispCtx.fillStyle = '#07130F';
        elevDispCtx.fillRect(0, 0, 256, 96);
        elevDispCtx.strokeStyle = '#38BDF8';
        elevDispCtx.lineWidth = 4;
        elevDispCtx.strokeRect(3, 3, 250, 90);
        elevDispCtx.fillStyle = '#35D99A';
        elevDispCtx.font = 'bold 34px monospace';
        elevDispCtx.textAlign = 'center';
        elevDispCtx.fillText(flStr, 128, 42);
        elevDispCtx.fillStyle = '#93C5FD';
        elevDispCtx.font = 'bold 18px sans-serif';
        elevDispCtx.fillText(String(statusText).slice(0, 18), 128, 76);
        elevDispTex.needsUpdate = true;
      }}
      updateElevCabDisplay(0, 'GROUND FLOOR');

      let cabDoorOpenProg = 0.0;
      let targetCabDoorOpen = 0.0;
      let activeElevLandingFloor = 0;
      function updateElevatorDoorsAnimation(delta) {{
        cabDoorOpenProg += (targetCabDoorOpen - cabDoorOpenProg) * Math.min(1.0, delta * 7.5);
        const shift = cabDoorOpenProg * 0.88;
        cabDoorL.position.x = -0.48 - shift;
        cabDoorR.position.x = 0.48 + shift;
        if (typeof elevatorLandingDoors !== 'undefined') {{
          Object.keys(elevatorLandingDoors).forEach(k => {{
            const ld = elevatorLandingDoors[k];
            if (!ld) return;
            const flNum = Number(k);
            const tgt = (flNum === activeElevLandingFloor) ? targetCabDoorOpen : 0.0;
            ld.openProg += (tgt - ld.openProg) * Math.min(1.0, delta * 7.5);
            const lShift = ld.openProg * 0.88;
            ld.left.position.x = -0.48 - lShift;
            ld.right.position.x = 0.48 + lShift;
          }});
        }}
      }}

      const elevCabLight = new THREE.PointLight(0xFFFBEB, 2.6, 14);
      elevCabLight.position.set(0, 1.05, 0);

      elevatorCab.add(
        cabFloor, cabCeiling, cabLedPanel, cabWallN, cabWallW, cabWallE,
        cabWainscotN, cabWainscotW, cabWainscotE, cabRailN, cabDoorL, cabDoorR,
        cabPierL, cabPierR, elevDispBoard, elevPanelBoard, elevCabLight
      );
      verticalConnectorsGroup.add(elevatorCab);

      const stairwellPositions = [
        {{ x: 6.0, z: 20.0 }},   // South
        {{ x: 0.0, z: -22.0 }},  // North
        {{ x: 22.0, z: 0.0 }},   // East
        {{ x: -22.0, z: 0.0 }}   // West
      ];
      const stairShaftMeshes = [];
      stairwellPositions.forEach(pos => {{
        const stairShaft = new THREE.Mesh(new THREE.BoxGeometry(4.4, 1.0, 4.4), new THREE.MeshStandardMaterial({{
          color: 0xF5B942, transparent: true, opacity: 0.18, roughness: 0.35, depthWrite: false
        }}));
        stairShaft.scale.y = elevatorHeight;
        stairShaft.position.set(pos.x, elevatorHeight / 2, pos.z);
        verticalConnectorsGroup.add(stairShaft);
        stairShaftMeshes.push(stairShaft);
      }});

      // Vertical Guide Rods for Exploded View
      stairwellPositions.concat([{{ x: -6.0, z: 18.0 }}]).forEach(pos => {{
        const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.14, 1.0, 8), new THREE.MeshBasicMaterial({{
          color: 0x35D99A, transparent: true, opacity: 0.45
        }}));
        rod.scale.y = 95;
        rod.position.set(pos.x, 47.5, pos.z);
        guideRodsGroup.add(rod);
      }});
      guideRodsGroup.visible = false;

      // 7. Procedural Interior Furnishings by Room Category
      function addRoomFurnishings(loc, floorGroup) {{
        const cat = loc.category;
        const pos = loc.pos;
        const fl = loc.floor;
        if (fl < 0) return;

        const fGroup = new THREE.Group();
        fGroup.position.set(pos.x, pos.y, pos.z);

        if (cat === 'lab') {{
          if (loc.id.includes('CS') || loc.id.includes('DATA')) {{
            // Computer Labs: Workstation Rows with Dual Monitors
            for (let row = -1.5; row <= 1.5; row += 1.5) {{
              const desk = new THREE.Mesh(new THREE.BoxGeometry(3.6, 0.7, 0.9), deskMat);
              desk.position.set(0, 0.35, row);
              const mon1 = new THREE.Mesh(new THREE.BoxGeometry(0.8, 0.45, 0.1), monitorMat);
              mon1.position.set(-0.6, 0.9, row);
              const mon2 = new THREE.Mesh(new THREE.BoxGeometry(0.8, 0.45, 0.1), monitorMat);
              mon2.position.set(0.6, 0.9, row);
              fGroup.add(desk, mon1, mon2);
            }}
          }} else if (loc.id.includes('HPC') || loc.id.includes('QUANTUM')) {{
            // Supercomputing Cluster: Server Racks with Blinking Cyan LED Activity
            [-1.2, 0, 1.2].forEach(rx => {{
              const rack = new THREE.Mesh(new THREE.BoxGeometry(0.9, 2.2, 1.2), metalTechMat);
              rack.position.set(rx, 1.1, 0);
              const led = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.1, 0.05), monitorMat);
              led.position.set(rx, 1.8, 0.61);
              fGroup.add(rack, led);
            }});
          }} else {{
            // Physics / Chem / Mech / ECE Labs: Workbenches & Apparatus
            const bench = new THREE.Mesh(new THREE.BoxGeometry(3.4, 0.85, 1.4), concreteMat);
            bench.position.set(0, 0.42, 0);
            const apparatus = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.6, 0.8), mullionMat);
            apparatus.position.set(0, 1.15, 0);
            fGroup.add(bench, apparatus);
          }}

        }} else if (cat === 'library') {{
          // Library: Bookshelves and Reading Table
          [-1.6, 1.6].forEach(bz => {{
            const shelf = new THREE.Mesh(new THREE.BoxGeometry(3.4, 2.0, 0.6), woodMat);
            shelf.position.set(0, 1.0, bz);
            fGroup.add(shelf);
          }});
          const table = new THREE.Mesh(new THREE.BoxGeometry(2.6, 0.7, 1.2), deskMat);
          table.position.set(0, 0.35, 0);
          fGroup.add(table);

        }} else if (cat === 'auditorium' || loc.id.includes('CONF') || loc.id.includes('DEAN') || loc.id.includes('HOD')) {{
          // Executive Conference Table with Seating
          const confTable = new THREE.Mesh(new THREE.CylinderGeometry(1.4, 1.4, 0.7, 16), woodMat);
          confTable.position.set(0, 0.35, 0);
          const screen = new THREE.Mesh(new THREE.BoxGeometry(2.8, 1.2, 0.1), monitorMat);
          screen.position.set(0, 1.8, -1.8);
          fGroup.add(confTable, screen);

        }} else if (cat === 'classroom' || loc.id.includes('SMART')) {{
          // Smart Classroom: Tiered Desks & Display Screen
          [-1.2, 0, 1.2].forEach(cz => {{
            const desk = new THREE.Mesh(new THREE.BoxGeometry(3.0, 0.7, 0.7), deskMat);
            desk.position.set(0, 0.35, cz);
            fGroup.add(desk);
          }});
          const board = new THREE.Mesh(new THREE.BoxGeometry(2.6, 1.1, 0.1), monitorMat);
          board.position.set(0, 1.6, -2.0);
          fGroup.add(board);
        }}

        floorGroup.add(fGroup);
      }}

      // 8. Intelligent Labeling Engine & 3D Spatial Nodes
      const labelTextureCache = {{}};
      const allLabelSprites = [];
      let activeFloorFilter = -1; // -1 for all floors
      let isSmartLabelsOn = true;
      let needsLabelUpdate = true;

      function createTextSprite(loc, isOutdoor, floorNum) {{
        const text = loc.name || loc.id;
        const locId = loc.id;
        const isLandmark = isOutdoor ||
          locId.includes('GATE') ||
          locId.includes('ADMIN') ||
          locId.includes('ELEVATOR') ||
          locId.includes('HPC') ||
          locId.includes('LIBRARY') ||
          locId.includes('DEAN') ||
          locId.includes('AUDITORIUM') ||
          locId.includes('RAMP');

        const cacheKey = text + '_' + (isLandmark ? 'lm' : 'rm');
        let tex = labelTextureCache[cacheKey];

        if (!tex) {{
          const canvas = document.createElement('canvas');
          canvas.width = 256;
          canvas.height = 64;
          const ctx = canvas.getContext('2d');

          // High-contrast badge background
          ctx.fillStyle = isLandmark ? 'rgba(7, 24, 18, 0.94)' : 'rgba(11, 28, 22, 0.88)';
          ctx.beginPath();
          if (ctx.roundRect) {{
            ctx.roundRect(3, 3, 250, 58, 8);
          }} else {{
            ctx.rect(3, 3, 250, 58);
          }}
          ctx.fill();

          // Border coding
          ctx.strokeStyle = isLandmark ? '#35D99A' : (floorNum === 0 ? '#10B981' : (isOutdoor ? '#35D99A' : '#60A5FA'));
          ctx.lineWidth = isLandmark ? 2.5 : 1.8;
          ctx.stroke();

          // Typography
          ctx.font = isLandmark ? 'bold 18px -apple-system, BlinkMacSystemFont, sans-serif' : '600 16px -apple-system, BlinkMacSystemFont, sans-serif';
          ctx.fillStyle = isLandmark ? '#FFFFFF' : '#E2E8F0';
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';

          let displayTxt = text;
          if (displayTxt.length > 18) {{
            displayTxt = displayTxt.substring(0, 17) + '…';
          }}
          ctx.fillText(displayTxt, 128, 32);

          tex = new THREE.CanvasTexture(canvas);
          tex.minFilter = THREE.LinearFilter;
          labelTextureCache[cacheKey] = tex;
        }}

        const mat = new THREE.SpriteMaterial({{
          map: tex,
          depthTest: true,
          depthWrite: false,
          transparent: true
        }});
        const sprite = new THREE.Sprite(mat);
        sprite.scale.set(5.2, 1.3, 1);
        return sprite;
      }}

      (DATA.locations || []).forEach(loc => {{
        const pos = loc.pos;
        const isOutdoor = loc.is_outdoor;
        const floor = loc.floor;
        const cat = (loc.category || 'office').toLowerCase();

        let nodeColor = 0x16A36A;
        if (cat === 'elevator') nodeColor = 0x60A5FA;
        else if (cat === 'stairs') nodeColor = 0xF5B942;
        else if (cat === 'restroom') nodeColor = 0x06B6D4;
        else if (cat === 'lab') nodeColor = 0x14B8A6;
        else if (cat === 'library') nodeColor = 0xF97316;
        else if (cat === 'auditorium') nodeColor = 0x8B5CF6;
        else if (cat === 'ramp') nodeColor = 0x35D99A;
        else if (cat === 'office') nodeColor = 0x64748B;
        else if (isOutdoor) nodeColor = 0x35D99A;

        // Differentiated Architectural Geometry instead of identical cubes
        const boxWidth = isOutdoor ? 5.6 : (cat === 'lab' || cat === 'auditorium' ? 5.2 : 4.4);
        const boxHeight = isOutdoor ? 2.2 : (cat === 'auditorium' ? 2.6 : 1.9);
        const targetGroup = isOutdoor ? outdoorGroup : ((floor >= 0 && floor < 5) ? fetFloorGroups[floor] : outdoorGroup);

        // Raycast bounding proxy + sleek low-profile floor pad / translucent bay
        const boxGeo = isOutdoor
          ? new THREE.CylinderGeometry(boxWidth * 0.5, boxWidth * 0.58, boxHeight, 6)
          : new THREE.BoxGeometry(boxWidth, boxHeight, boxWidth);
        const boxMat = new THREE.MeshStandardMaterial({{
          color: nodeColor,
          roughness: 0.48,
          metalness: 0.16,
          transparent: true,
          opacity: isOutdoor ? 0.85 : (cat === 'lab' || cat === 'classroom' || cat === 'library' ? 0.34 : 0.68)
        }});
        const nodeMesh = new THREE.Mesh(boxGeo, boxMat);
        nodeMesh.position.set(pos.x, pos.y + boxHeight / 2, pos.z);
        nodeMesh.castShadow = true;
        nodeMesh.receiveShadow = true;

        // Architectural Partition Framing on Indoor Rooms & Pods
        if (!isOutdoor && (cat === 'lab' || cat === 'classroom' || cat === 'library' || cat === 'office')) {{
          const trimGeo = new THREE.BoxGeometry(boxWidth + 0.25, 0.18, boxWidth + 0.25);
          const trimBase = new THREE.Mesh(trimGeo, new THREE.MeshStandardMaterial({{ color: nodeColor, roughness: 0.45 }}));
          trimBase.position.y = -boxHeight / 2 + 0.09;
          nodeMesh.add(trimBase);

          // U-shaped room corner posts to define bay boundary without blocking interior furniture
          const postH = 2.1;
          [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sz]) => {{
            const post = new THREE.Mesh(new THREE.BoxGeometry(0.18, postH, 0.18), mullionMat);
            post.position.set(sx * (boxWidth / 2 - 0.1), postH / 2 - boxHeight / 2, sz * (boxWidth / 2 - 0.1));
            nodeMesh.add(post);
          }});
        }} else if (!isOutdoor && cat === 'restroom') {{
          const arch = new THREE.Mesh(new THREE.TorusGeometry(1.1, 0.14, 8, 16, Math.PI), new THREE.MeshStandardMaterial({{ color: 0x06B6D4 }}));
          arch.position.set(0, 0.2, boxWidth / 2);
          nodeMesh.add(arch);
        }}

        // Floating Gem Indicator (compact, restrained)
        const gemGeo = new THREE.OctahedronGeometry(0.45, 0);
        const gemMat = new THREE.MeshStandardMaterial({{ color: nodeColor, emissive: nodeColor, emissiveIntensity: 0.45 }});
        const gemMesh = new THREE.Mesh(gemGeo, gemMat);
        gemMesh.position.set(0, boxHeight / 2 + 0.65, 0);
        nodeMesh.add(gemMesh);

        // Intelligent Sprite Creation with Priority Metadata
        const locId = loc.id;
        const isLandmark = isOutdoor ||
          locId.includes('GATE') ||
          locId.includes('ADMIN') ||
          locId.includes('ELEVATOR') ||
          locId.includes('HPC') ||
          locId.includes('LIBRARY') ||
          locId.includes('DEAN') ||
          locId.includes('AUDITORIUM') ||
          locId.includes('RAMP');

        const sprite = createTextSprite(loc, isOutdoor, floor);
        const baseSpriteY = pos.y + boxHeight + 1.6;
        sprite.position.set(pos.x, baseSpriteY, pos.z);

        sprite.userData = {{
          locationId: loc.id,
          name: loc.name,
          floor: floor,
          baseY: baseSpriteY,
          isOutdoor: isOutdoor,
          isLandmark: isLandmark,
          isSelected: (loc.id === DATA.config.selected_location_id),
          isOrigin: (DATA.active_route && DATA.active_route.path && DATA.active_route.path[0] === loc.id),
          isDest: (DATA.active_route && DATA.active_route.path && DATA.active_route.path[DATA.active_route.path.length - 1] === loc.id)
        }};

        labelsGroup.add(sprite);
        allLabelSprites.push(sprite);

        nodeMesh.userData = {{
          locationData: loc,
          sprite: sprite,
          gem: gemMesh,
          boxHeight: boxHeight,
          originalColor: new THREE.Color(nodeColor),
          hoverColor: new THREE.Color(nodeColor).clone().multiplyScalar(1.32)
        }};

        if (isOutdoor) {{
          outdoorGroup.add(nodeMesh);
        }} else if (floor >= 0 && floor < 5) {{
          targetGroup.add(nodeMesh);
          addRoomFurnishings(loc, targetGroup);
        }}

        interactiveLocations.push(nodeMesh);
        locationMeshMap[loc.id] = nodeMesh;
      }});

      enhanceFetArchitecture({{
        fetFloorGroups,
        floorElevations,
        verticalConnectorsGroup,
        fetBuildingGroup
      }});

      // Intelligent Label Visibility & Screen-Space Decluttering
      function updateSmartLabels() {{
        if (!isSmartLabelsOn) {{
          labelsGroup.visible = false;
          return;
        }}
        labelsGroup.visible = true;

        const camDist = camera.position.distanceTo(controls.target);
        const tempV = new THREE.Vector3();
        const visibleScreenPoints = [];

        allLabelSprites.forEach(sprite => {{
          const u = sprite.userData;
          const isImmersiveCam = document.body.classList.contains('fpp-ui-immersive');
          const spriteDistCam = sprite.position.distanceTo(camera.position);

          if (isImmersiveCam && spriteDistCam < 16.5) {{
            sprite.visible = false;
            return;
          }}

          // Priority 1: Selected target, route origin, route destination ALWAYS stay visible (outside close FPP lens bubble)!
          if (u.isSelected || u.isOrigin || u.isDest) {{
            sprite.visible = true;
            if (isImmersiveCam) {{
              sprite.scale.set(4.6, 1.15, 1);
            }} else {{
              sprite.scale.set(6.8, 1.7, 1);
            }}
            return;
          }}

          // Priority 2: Floor isolation filter
          if (activeFloorFilter >= 0) {{
            if (u.floor !== activeFloorFilter) {{
              sprite.visible = false;
              return;
            }}
          }}

          // Priority 3: Distance Level of Detail (LOD)
          if (camDist > 120) {{
            // Far zoom: only major landmarks
            sprite.visible = u.isLandmark;
          }} else if (camDist > 65) {{
            // Medium zoom: landmarks, outdoor points, or active floor points
            sprite.visible = u.isLandmark || (activeFloorFilter >= 0 && u.floor === activeFloorFilter);
          }} else {{
            // Close zoom: show room labels on the visible floor
            sprite.visible = (activeFloorFilter >= 0) ? (u.floor === activeFloorFilter) : (u.isLandmark || u.floor === 0 || u.floor === 4);
          }}

          // Priority 4: Screen-space density decluttering (Prevent overlapping!)
          if (sprite.visible) {{
            tempV.copy(sprite.position);
            tempV.project(camera);

            // Outside screen frustum
            if (tempV.z > 1.0 || Math.abs(tempV.x) > 1.15 || Math.abs(tempV.y) > 1.15) {{
              sprite.visible = false;
              return;
            }}

            const sx = (tempV.x * 0.5 + 0.5) * container.clientWidth;
            const sy = (-(tempV.y * 0.5) + 0.5) * container.clientHeight;

            // Check distance against already visible labels
            for (let i = 0; i < visibleScreenPoints.length; i++) {{
              const p = visibleScreenPoints[i];
              const distSq = (sx - p.x) * (sx - p.x) + (sy - p.y) * (sy - p.y);
              if (distSq < 1500) {{ // closer than ~38px
                if (!u.isLandmark) {{
                  sprite.visible = false;
                  return;
                }}
              }}
            }}
            visibleScreenPoints.push({{ x: sx, y: sy }});
          }}
        }});
      }}

      // 9. Render Pathways (Corridors, Ramps, Roads, Vertical Elevators & Stairs)
      const pathwayMeshes = {{
        stepfree: [],
        ramp: [],
        elevator: [],
        stairs: [],
        blocked: []
      }};

      (DATA.pathways || []).forEach(edge => {{
        const uPos = edge.source_pos;
        const vPos = edge.dest_pos;

        if (edge.is_cross_floor) return;

        const yLevel = uPos.y + 0.08;
        const p1 = new THREE.Vector3(uPos.x, yLevel, uPos.z);
        const p2 = new THREE.Vector3(vPos.x, yLevel, vPos.z);
        const dist = p1.distanceTo(p2);
        const width = edge.is_outdoor ? 2.5 : 1.4;

        const pathGeo = new THREE.PlaneGeometry(width, dist);
        const isStoneWalk = edge.source_floor === -1 && !edge.is_blocked;
        const pathMat = new THREE.MeshStandardMaterial({{
          color: new THREE.Color(isStoneWalk ? '#9AA5A0' : edge.color),
          roughness: isStoneWalk ? 0.82 : 0.6,
          metalness: isStoneWalk ? 0.05 : 0.2,
          side: THREE.DoubleSide
        }});
        const pathMesh = new THREE.Mesh(pathGeo, pathMat);
        pathMesh.position.set((p1.x + p2.x) / 2, yLevel, (p1.z + p2.z) / 2);
        pathMesh.rotation.x = -Math.PI / 2;

        const angle = Math.atan2(p2.x - p1.x, p2.z - p1.z);
        pathMesh.rotation.z = -angle;
        pathMesh.receiveShadow = true;

        // Clean accessibility border trim on outdoor stone footpaths (keeps route ribbons clear above ground)
        if (isStoneWalk) {{
          const edgeStripGeo = new THREE.PlaneGeometry(width + 0.34, dist);
          const edgeStripMat = new THREE.MeshStandardMaterial({{
            color: new THREE.Color(edge.color),
            roughness: 0.7,
            metalness: 0.1,
            transparent: true,
            opacity: 0.72,
            side: THREE.DoubleSide
          }});
          const edgeStripMesh = new THREE.Mesh(edgeStripGeo, edgeStripMat);
          edgeStripMesh.position.set((p1.x + p2.x) / 2, yLevel - 0.008, (p1.z + p2.z) / 2);
          edgeStripMesh.rotation.x = -Math.PI / 2;
          edgeStripMesh.rotation.z = -angle;
          outdoorGroup.add(edgeStripMesh);
        }}

        if (edge.source_floor === -1) {{
          outdoorGroup.add(pathMesh);
        }} else if (edge.source_floor >= 0 && edge.source_floor < 5) {{
          fetFloorGroups[edge.source_floor].add(pathMesh);
        }}

        // Group into pathway layers
        if (edge.is_blocked) pathwayMeshes.blocked.push(pathMesh);
        else if (edge.has_elevator) pathwayMeshes.elevator.push(pathMesh);
        else if (edge.has_stairs) pathwayMeshes.stairs.push(pathMesh);
        else if (edge.has_ramp) pathwayMeshes.ramp.push(pathMesh);
        else pathwayMeshes.stepfree.push(pathMesh);

        // If blocked hazard, add 3D glowing barrier with hazard stripes
        if (edge.is_blocked) {{
          const barrierGeo = new THREE.BoxGeometry(1.8, 1.1, 0.5);
          const barrierMat = new THREE.MeshStandardMaterial({{
            color: 0xF87171, emissive: 0xDC2626, emissiveIntensity: 1.2
          }});
          const barrierMesh = new THREE.Mesh(barrierGeo, barrierMat);
          barrierMesh.position.set((p1.x + p2.x) / 2, yLevel + 0.55, (p1.z + p2.z) / 2);
          barrierMesh.rotation.y = angle;
          scene.add(barrierMesh);
          pathwayMeshes.blocked.push(barrierMesh);
        }}
      }});

      // 10. Live 3D Navigation Route Spline, Transition Indicators & Playback (Phase 15 Upgraded)
      let routeCurve = null;
      let routeStaticGroup = new THREE.Group();
      routeGroup.add(routeStaticGroup);
      let navAvatarGroup = null;
      let navRingMesh = null;
      let navConeMesh = null;
      let routeStartPinMesh = null;
      let routeDestPinMesh = null;
      let isRouteAnimating = true;
      let isCameraFollowingNav = false;
      const speedOptions = [1.0, 1.5, 2.0, 0.5];
      let speedOptIdx = 0;
      let animSpeedMultiplier = 1.0;

      // Navigation session state variables
      let navWaypoints = [];
      let navSteps = [];
      let currentNavStepIndex = 0;
      let navStepInterpolation = 0.0;
      let isNavigationActive = false;
      let hasArrivedAtDestination = false;

      const navCard = document.getElementById('nav-live-card');
      const navBadge = document.getElementById('nav-hud-state');
      const navDistText = document.getElementById('nav-hud-dist');
      const navIcon = document.getElementById('nav-hud-icon');
      const navInstructionText = document.getElementById('nav-hud-text');
      const navTransitionMeta = document.getElementById('nav-transition-meta');
      const navProgressBar = document.getElementById('nav-hud-progress');
      const navStepCountText = document.getElementById('nav-hud-step-count');

      const btnNavPrev = document.getElementById('nav-btn-prev');
      const btnNavPlayPause = document.getElementById('nav-btn-playpause');
      const btnNavNext = document.getElementById('nav-btn-next');
      const btnNavRestart = document.getElementById('nav-btn-restart');
      const btnNavSpeed = document.getElementById('nav-btn-speed');
      const btnNavFollow = document.getElementById('nav-btn-follow');

      function getWaypointDynamicPos(wp) {{
        const extraY = (wp && typeof wp.floor === 'number' && wp.floor >= 0 && wp.floor < 5)
          ? fetFloorGroups[wp.floor].position.y
          : 0.0;
        return new THREE.Vector3(wp.x, wp.y + extraY, wp.z);
      }}

      function clearGroupChildren(grp) {{
        while (grp.children.length > 0) {{
          const child = grp.children[0];
          grp.remove(child);
          if (child.userData && child.userData.disposeGeo && child.geometry && child.geometry.dispose) {{
            child.geometry.dispose();
          }}
          if (child.userData && child.userData.disposeMat && child.material && child.material.dispose) {{
            child.material.dispose();
          }}
        }}
      }}

      let routeOverviewTube = null;
      let routeFppLineMesh = null;

      function syncRouteAppearanceForMode() {{
        const isImm = document.body.classList.contains('fpp-ui-immersive');
        if (routeOverviewTube) routeOverviewTube.visible = !isImm;
        if (routeFppLineMesh) routeFppLineMesh.visible = isImm;
        if (typeof stairShaftMeshes !== 'undefined') {{
          stairShaftMeshes.forEach(m => {{
            if (m && m.material) m.material.opacity = isImm ? 0.05 : 0.18;
          }});
        }}
        if (typeof routeStaticGroup !== 'undefined' && routeStaticGroup) {{
          routeStaticGroup.children.forEach(ch => {{
            if (ch && ch.userData && ch.userData.overviewOnly) ch.visible = !isImm;
          }});
        }}
        if (typeof elevShaft !== 'undefined' && elevShaft && elevShaft.material) {{
          elevShaft.material.opacity = isImm ? 0.04 : 0.14;
          elevShaft.visible = !isImm;
        }}
      }}

      function rebuildRouteGeometry() {{
        clearGroupChildren(routeStaticGroup);
        routeOverviewTube = null;
        routeFppLineMesh = null;
        if (!navWaypoints || navWaypoints.length < 2) return;

        // Ground points flush along walkway/corridor floor surface instead of hovering
        const curvePoints = navWaypoints.map(wp => {{
          const gp = getWaypointDynamicPos(wp);
          gp.y = wp.floor < 0 ? 0.06 : Math.max(0.06, gp.y - 0.16);
          return gp;
        }});
        routeCurve = new THREE.CatmullRomCurve3(curvePoints, false, 'catmullrom', 0.14);

        // 1A. Clean Slim Overview Trajectory Ribbon (radius 0.18 -> clear from bird's-eye view)
        const ovGeo = new THREE.TubeGeometry(routeCurve, Math.max(80, navWaypoints.length * 22), 0.18, 10, false);
        const ovMat = new THREE.MeshStandardMaterial({{
          color: 0x10B981,
          emissive: 0x059669,
          emissiveIntensity: 0.42,
          roughness: 0.35,
          metalness: 0.25,
          transparent: true,
          opacity: 0.90
        }});
        routeOverviewTube = new THREE.Mesh(ovGeo, ovMat);
        routeOverviewTube.renderOrder = 10;
        routeOverviewTube.userData.disposeGeo = true;
        routeOverviewTube.userData.disposeMat = true;
        routeStaticGroup.add(routeOverviewTube);

        // 1B. Sleek Grounded First-Person Guide Line (radius 0.055 -> unobtrusive floor guide)
        const fppGeo = new THREE.TubeGeometry(routeCurve, Math.max(96, navWaypoints.length * 24), 0.055, 8, false);
        const fppMat = new THREE.MeshStandardMaterial({{
          color: 0x35D99A,
          emissive: 0x059669,
          emissiveIntensity: 0.24,
          roughness: 0.45,
          metalness: 0.15,
          transparent: true,
          opacity: 0.78
        }});
        routeFppLineMesh = new THREE.Mesh(fppGeo, fppMat);
        routeFppLineMesh.renderOrder = 10;
        routeFppLineMesh.userData.disposeGeo = true;
        routeFppLineMesh.userData.disposeMat = true;
        routeStaticGroup.add(routeFppLineMesh);

        // 2. Subtle Flush Floor Chevrons & Turn/Junction Ring Indicators
        const arrowShape = new THREE.Shape();
        arrowShape.moveTo(0, 0.36);
        arrowShape.lineTo(0.28, -0.20);
        arrowShape.lineTo(0.11, -0.20);
        arrowShape.lineTo(0, 0.04);
        arrowShape.lineTo(-0.11, -0.20);
        arrowShape.lineTo(-0.28, -0.20);
        arrowShape.closePath();
        const chevFlatGeo = new THREE.ShapeGeometry(arrowShape);
        chevFlatGeo.rotateX(-Math.PI / 2);

        const arrowMat = new THREE.MeshBasicMaterial({{
          color: 0xF5B942,
          transparent: true,
          opacity: 0.85,
          side: THREE.DoubleSide
        }});
        const rampChevMat = new THREE.MeshBasicMaterial({{
          color: 0x35D99A,
          transparent: true,
          opacity: 0.90,
          side: THREE.DoubleSide
        }});

        for (let i = 0; i < curvePoints.length - 1; i++) {{
          const pA = curvePoints[i];
          const pB = curvePoints[i + 1];
          const segDist = pA.distanceTo(pB);
          const stepInfo = (navSteps && navSteps[i]) ? navSteps[i] : null;
          const isVertical = (stepInfo && stepInfo.from_floor !== stepInfo.to_floor) || (Math.abs(pB.y - pA.y) > 2.0);
          const isOutdoorToIndoor = (navWaypoints[i].floor === -1 && navWaypoints[i + 1].floor >= 0) ||
            (navWaypoints[i].floor >= 0 && navWaypoints[i + 1].floor === -1);

          // Flush Ground Turn/Junction Ring (replaces chunky corridor-blocking floating sphere)
          if (i > 0) {{
            const isIndoor = navWaypoints[i].floor >= 0;
            const ringMarker = new THREE.Mesh(
              new THREE.RingGeometry(0.26, 0.42, 20),
              new THREE.MeshBasicMaterial({{
                color: isIndoor ? 0x38BDF8 : 0x35D99A,
                transparent: true,
                opacity: 0.72,
                side: THREE.DoubleSide
              }})
            );
            ringMarker.rotation.x = -Math.PI / 2;
            ringMarker.position.set(pA.x, pA.y + 0.03, pA.z);
            ringMarker.renderOrder = 11;
            routeStaticGroup.add(ringMarker);
          }}

          if (isVertical) {{
            // Distinct Vertical Floor Transfer Ring (Cyan for Elevator, Amber for Stairway)
            const isElev = stepInfo && stepInfo.has_elevator;
            const transRing = new THREE.Mesh(
              new THREE.TorusGeometry(0.95, 0.10, 8, 24),
              new THREE.MeshStandardMaterial({{
                color: isElev ? 0x38BDF8 : 0xF5B942,
                emissive: isElev ? 0x0284C7 : 0xD97706,
                emissiveIntensity: 0.45
              }})
            );
            transRing.rotation.x = Math.PI / 2;
            transRing.position.set(pA.x, (pA.y + pB.y) / 2, pA.z);
            transRing.userData.overviewOnly = true;
            routeStaticGroup.add(transRing);
          }} else {{
            if (isOutdoorToIndoor) {{
              // Flush Entrance Threshold Ground Arch Pad marking Outdoor <-> Indoor Portal
              const portalPad = new THREE.Mesh(
                new THREE.RingGeometry(0.55, 0.85, 24),
                new THREE.MeshBasicMaterial({{
                  color: 0x35D99A,
                  transparent: true,
                  opacity: 0.78,
                  side: THREE.DoubleSide
                }})
              );
              const midEnt = new THREE.Vector3().addVectors(pA, pB).multiplyScalar(0.5);
              portalPad.rotation.x = -Math.PI / 2;
              portalPad.position.set(midEnt.x, midEnt.y + 0.04, midEnt.z);
              routeStaticGroup.add(portalPad);
            }}
            if (segDist > 5.0) {{
              const nChevrons = Math.max(1, Math.min(6, Math.floor(segDist / 12.0)));
              const matToUse = (stepInfo && stepInfo.has_ramp) ? rampChevMat : arrowMat;
              for (let c = 1; c <= nChevrons; c++) {{
                const t = c / (nChevrons + 1);
                const chevMesh = new THREE.Mesh(chevFlatGeo, matToUse);
                chevMesh.position.lerpVectors(pA, pB, t);
                chevMesh.position.y += 0.045;
                chevMesh.lookAt(pB.x, chevMesh.position.y, pB.z);
                chevMesh.renderOrder = 11;
                routeStaticGroup.add(chevMesh);
              }}
            }}
          }}
        }}

        // 3. Origin Ground Beacon Ring + Subtle Pin
        const startPt = curvePoints[0];
        const startPin = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.65, 2.2, 16), new THREE.MeshStandardMaterial({{
          color: 0x35D99A, emissive: 0x16A36A, emissiveIntensity: 0.55
        }}));
        startPin.position.set(startPt.x, startPt.y + 1.1, startPt.z);
        routeStartPinMesh = startPin;
        routeStaticGroup.add(startPin);

        // 4. Destination Subtle Beacon
        const destPt = curvePoints[curvePoints.length - 1];
        const destPin = new THREE.Mesh(new THREE.SphereGeometry(0.65, 16, 16), new THREE.MeshStandardMaterial({{
          color: 0xEF4444, emissive: 0xB91C1C, emissiveIntensity: 0.65, transparent: true, opacity: 0.85
        }}));
        destPin.position.set(destPt.x, destPt.y + 0.95, destPt.z);
        routeDestPinMesh = destPin;
        routeStaticGroup.add(destPin);

        if (typeof syncRouteAppearanceForMode === 'function') {{
          syncRouteAppearanceForMode();
        }}
      }}

      function formatFloorShort(fl) {{
        if (fl === -1) return 'Outdoor Grounds';
        if (fl === 0) return 'Ground (0F)';
        return 'Level ' + fl + ' (' + fl + 'F)';
      }}

      function updateNavHUD() {{
        if (!navCard || navWaypoints.length < 2) return;
        navCard.classList.remove('hidden');

        const totalSteps = Math.max(1, navWaypoints.length - 1);
        const currIdx = Math.min(currentNavStepIndex, totalSteps - 1);
        const stepData = (navSteps && navSteps[currIdx]) ? navSteps[currIdx] : null;

        if (hasArrivedAtDestination) {{
          navBadge.className = 'nav-hud-badge arrived';
          navBadge.innerText = 'ARRIVED';
          navIcon.innerText = '🎯';
          const lastWp = navWaypoints[navWaypoints.length - 1];
          const destName = lastWp.name || 'Destination';
          navInstructionText.innerText = 'You have arrived at ' + destName + '!';
          if (navTransitionMeta) {{
            navTransitionMeta.style.display = 'block';
            navTransitionMeta.innerText = '🎯 Arrived · ' + formatFloorShort(lastWp.floor) + ' · ' + destName;
          }}
          navDistText.innerText = '0 m remaining';
          navProgressBar.style.width = '100%';
          navStepCountText.innerText = 'Completed (' + totalSteps + '/' + totalSteps + ')';
          btnNavPlayPause.innerText = '🔄';
          return;
        }}

        if (stepData && stepData.has_elevator) {{
          navBadge.className = 'nav-hud-badge';
          navBadge.innerText = 'ELEVATOR';
        }} else if (stepData && stepData.has_stairs) {{
          navBadge.className = 'nav-hud-badge';
          navBadge.innerText = 'STAIRWAY';
        }} else if (stepData && stepData.from_floor === -1 && stepData.to_floor >= 0) {{
          navBadge.className = 'nav-hud-badge';
          navBadge.innerText = 'ENTRANCE';
        }} else if (DATA.live_navigation && DATA.live_navigation.reroute_state && DATA.live_navigation.active) {{
          navBadge.className = 'nav-hud-badge';
          navBadge.innerText = DATA.live_navigation.reroute_state;
        }} else {{
          navBadge.className = 'nav-hud-badge';
          navBadge.innerText = isNavigationActive ? 'NAVIGATING' : 'PAUSED';
        }}

        if (stepData) {{
          navIcon.innerText = stepData.has_elevator ? '🛗' : (stepData.has_stairs ? '🪜' : (stepData.has_ramp ? '♿' : '🚶'));
          navInstructionText.innerText = stepData.instruction || ('Head to ' + stepData.to_name);
          navDistText.innerText = stepData.distance + ' m segment';
          if (navTransitionMeta) {{
            let tLabel = 'Step-Free Corridor';
            if (stepData.has_elevator) tLabel = 'Elevator Transfer';
            else if (stepData.has_stairs) tLabel = 'Staircase Transition';
            else if (stepData.from_floor === -1 && stepData.to_floor >= 0) tLabel = 'Outdoor → Indoor Entrance';
            else if (stepData.from_floor >= 0 && stepData.to_floor === -1) tLabel = 'Indoor → Outdoor Exit';
            else if (stepData.has_ramp) tLabel = 'ADA Accessible Ramp';
            const floorSpan = (stepData.from_floor === stepData.to_floor)
              ? formatFloorShort(stepData.from_floor)
              : (formatFloorShort(stepData.from_floor) + ' → ' + formatFloorShort(stepData.to_floor));
            navTransitionMeta.style.display = 'block';
            navTransitionMeta.innerText = tLabel + ' · ' + floorSpan + ' · ' + (stepData.to_name || '');
          }}
        }} else {{
          navIcon.innerText = '🧭';
          navInstructionText.innerText = 'Proceed along active route.';
          if (navTransitionMeta) navTransitionMeta.style.display = 'none';
        }}

        const overallPct = Math.min(100, Math.round(((currIdx + navStepInterpolation) / totalSteps) * 100));
        navProgressBar.style.width = overallPct + '%';
        navStepCountText.innerText = 'Step ' + (currIdx + 1) + ' of ' + totalSteps;
        btnNavPlayPause.innerText = isNavigationActive ? '⏸️' : '▶️';
      }}

      if (DATA.active_route && DATA.active_route.success && DATA.active_route.waypoints.length > 1) {{
        document.getElementById('legend-route').style.display = 'flex';

        navWaypoints = DATA.active_route.waypoints;
        navSteps = DATA.active_route.steps || [];
        rebuildRouteGeometry();

        // Interactive Real-Time Navigation Avatar Marker (User Position)
        const startPt = getWaypointDynamicPos(navWaypoints[0]);
        navAvatarGroup = new THREE.Group();
        navAvatarGroup.position.copy(startPt);

        const ringGeo = new THREE.RingGeometry(0.85, 1.25, 32);
        ringGeo.rotateX(-Math.PI / 2);
        const ringMat = new THREE.MeshBasicMaterial({{
          color: 0x35D99A,
          side: THREE.DoubleSide,
          transparent: true,
          opacity: 0.85
        }});
        navRingMesh = new THREE.Mesh(ringGeo, ringMat);
        navRingMesh.position.y = 0.08;
        navAvatarGroup.add(navRingMesh);

        const coneGeo = new THREE.ConeGeometry(0.55, 1.45, 16);
        coneGeo.rotateX(Math.PI / 2);
        const coneMat = new THREE.MeshStandardMaterial({{
          color: 0x10B981,
          emissive: 0x35D99A,
          emissiveIntensity: 0.75,
          metalness: 0.35,
          roughness: 0.25
        }});
        navConeMesh = new THREE.Mesh(coneGeo, coneMat);
        navConeMesh.position.y = 0.75;
        navAvatarGroup.add(navConeMesh);

        const avatarOrb = new THREE.Mesh(
          new THREE.SphereGeometry(0.42, 16, 16),
          new THREE.MeshBasicMaterial({{ color: 0xFFFFFF }})
        );
        avatarOrb.position.y = 1.6;
        navAvatarGroup.add(avatarOrb);

        const avatarLight = new THREE.PointLight(0x35D99A, 2.2, 18);
        avatarLight.position.y = 1.6;
        navAvatarGroup.add(avatarLight);

        routeGroup.add(navAvatarGroup);

        if (DATA.live_navigation && typeof DATA.live_navigation.completed_idx === 'number') {{
          currentNavStepIndex = Math.min(
            Math.max(0, DATA.live_navigation.completed_idx),
            navWaypoints.length - 1
          );
          if (DATA.live_navigation.active) {{
            isNavigationActive = !isReducedMotion;
          }}
        }} else if (DATA.navigation_session) {{
          currentNavStepIndex = Math.min(
            DATA.navigation_session.current_step_index || 0,
            navWaypoints.length - 1
          );
          if (DATA.navigation_session.state === 'NAVIGATING') {{
            isNavigationActive = true;
          }} else if (DATA.navigation_session.state === 'ARRIVED') {{
            hasArrivedAtDestination = true;
            currentNavStepIndex = navWaypoints.length - 1;
          }}
        }} else {{
          isNavigationActive = !isReducedMotion;
        }}

        updateNavHUD();

        if (btnNavPlayPause) {{
          btnNavPlayPause.addEventListener('click', () => {{
            if (hasArrivedAtDestination) {{
              hasArrivedAtDestination = false;
              currentNavStepIndex = 0;
              navStepInterpolation = 0.0;
              isNavigationActive = true;
            }} else {{
              isNavigationActive = !isNavigationActive;
            }}
            updateNavHUD();
          }});
        }}
        if (btnNavNext) {{
          btnNavNext.addEventListener('click', () => {{
            if (currentNavStepIndex < navWaypoints.length - 2) {{
              currentNavStepIndex++;
              navStepInterpolation = 0.0;
            }} else {{
              currentNavStepIndex = navWaypoints.length - 1;
              hasArrivedAtDestination = true;
              isNavigationActive = false;
            }}
            updateNavHUD();
          }});
        }}
        if (btnNavPrev) {{
          btnNavPrev.addEventListener('click', () => {{
            hasArrivedAtDestination = false;
            if (currentNavStepIndex > 0) {{
              currentNavStepIndex--;
              navStepInterpolation = 0.0;
            }}
            updateNavHUD();
          }});
        }}
        if (btnNavRestart) {{
          btnNavRestart.addEventListener('click', () => {{
            hasArrivedAtDestination = false;
            currentNavStepIndex = 0;
            navStepInterpolation = 0.0;
            isNavigationActive = true;
            updateNavHUD();
          }});
        }}
        if (btnNavSpeed) {{
          btnNavSpeed.addEventListener('click', () => {{
            speedOptIdx = (speedOptIdx + 1) % speedOptions.length;
            animSpeedMultiplier = speedOptions[speedOptIdx];
            btnNavSpeed.innerText = animSpeedMultiplier + 'x';
          }});
        }}
        if (btnNavFollow) {{
          btnNavFollow.addEventListener('click', () => {{
            isCameraFollowingNav = !isCameraFollowingNav;
            btnNavFollow.classList.toggle('active', isCameraFollowingNav);
            liveCameraMode = isCameraFollowingNav ? 'follow_route' : 'free';
          }});
        }}
      }}

      // Phase 19 Live User Beacon, Accuracy Disk & Camera Mode Controller
      let liveUserBeaconGroup = null;
      let liveUserAccMesh = null;
      let liveNextWaypointHalo = null;
      let liveCameraMode = 'free';

      function getFixWorldPos(fixObj) {{
        if (!fixObj || typeof fixObj.x !== 'number' || typeof fixObj.y !== 'number') return null;
        const fl = (typeof fixObj.floor === 'number') ? fixObj.floor : -1;
        const baseElev = (typeof fixObj.y_elev === 'number')
          ? fixObj.y_elev
          : ((fl >= 0 && fl < 5) ? floorElevations[fl] : 0.5);
        const extraY = (fl >= 0 && fl < 5 && fetFloorGroups[fl]) ? fetFloorGroups[fl].position.y : 0.0;
        return new THREE.Vector3(fixObj.x, baseElev + extraY, fixObj.y);
      }}

      if (DATA.live_navigation && DATA.live_navigation.fix) {{
        const fixPos = getFixWorldPos(DATA.live_navigation.fix);
        if (fixPos) {{
          const isSim = !!DATA.live_navigation.fix.simulated;
          const beaconHex = isSim ? 0xC084FC : 0x38BDF8;
          liveUserBeaconGroup = new THREE.Group();
          liveUserBeaconGroup.position.copy(fixPos);

          const accM = Number(DATA.live_navigation.fix.accuracy_m || 0);
          if (accM > 0) {{
            const accRadius = Math.max(2.2, Math.min(75.0, accM));
            const accDiskGeo = new THREE.CircleGeometry(accRadius, 40);
            accDiskGeo.rotateX(-Math.PI / 2);
            const accDiskMat = new THREE.MeshBasicMaterial({{
              color: beaconHex,
              transparent: true,
              opacity: 0.16,
              side: THREE.DoubleSide,
              depthWrite: false
            }});
            const accDisk = new THREE.Mesh(accDiskGeo, accDiskMat);
            accDisk.position.y = 0.08;
            liveUserBeaconGroup.add(accDisk);

            const accRingGeo = new THREE.RingGeometry(Math.max(0.5, accRadius - 0.35), accRadius, 40);
            accRingGeo.rotateX(-Math.PI / 2);
            const accRingMat = new THREE.MeshBasicMaterial({{
              color: beaconHex,
              transparent: true,
              opacity: 0.72,
              side: THREE.DoubleSide
            }});
            liveUserAccMesh = new THREE.Mesh(accRingGeo, accRingMat);
            liveUserAccMesh.position.y = 0.11;
            liveUserBeaconGroup.add(liveUserAccMesh);
          }}

          const mastGeo = new THREE.CylinderGeometry(0.18, 0.45, 3.8, 12);
          const mastMat = new THREE.MeshStandardMaterial({{
            color: beaconHex, emissive: beaconHex, emissiveIntensity: 0.75
          }});
          const mast = new THREE.Mesh(mastGeo, mastMat);
          mast.position.y = 1.9;
          liveUserBeaconGroup.add(mast);

          const orbMesh = new THREE.Mesh(
            new THREE.SphereGeometry(0.95, 18, 18),
            new THREE.MeshBasicMaterial({{ color: 0xFFFFFF }})
          );
          orbMesh.position.y = 4.1;
          liveUserBeaconGroup.add(orbMesh);

          routeGroup.add(liveUserBeaconGroup);
        }}

        const nextWpId = DATA.live_navigation.next_waypoint_id;
        if (nextWpId && locationMeshMap[nextWpId]) {{
          const wpMesh = locationMeshMap[nextWpId];
          const wpLoc = wpMesh.userData.locationData;
          const fl = wpLoc.floor;
          const extraY = (fl >= 0 && fl < 5 && fetFloorGroups[fl]) ? fetFloorGroups[fl].position.y : 0.0;
          liveNextWaypointHalo = new THREE.Mesh(
            new THREE.RingGeometry(2.1, 2.8, 28),
            new THREE.MeshBasicMaterial({{ color: 0x38BDF8, side: THREE.DoubleSide, transparent: true, opacity: 0.88 }})
          );
          liveNextWaypointHalo.rotation.x = -Math.PI / 2;
          liveNextWaypointHalo.position.set(wpLoc.pos.x, wpLoc.pos.y + extraY + 0.25, wpLoc.pos.z);
          routeGroup.add(liveNextWaypointHalo);
        }}
      }}

      // 11. Raycasting, Selection Highlight Halo & Location Inspector
      const raycaster = new THREE.Raycaster();
      const mouse = new THREE.Vector2();
      let hoveredNode = null;
      let selectedNode = null;

      // Crisp 3D Highlight Ring for Selected Location
      const selectionHalo = new THREE.Mesh(
        new THREE.RingGeometry(3.1, 3.85, 32),
        new THREE.MeshBasicMaterial({{ color: 0x35D99A, side: THREE.DoubleSide, transparent: true, opacity: 0.9 }})
      );
      selectionHalo.rotation.x = -Math.PI / 2;
      selectionHalo.visible = false;
      selectionHaloGroup.add(selectionHalo);

      const locationCard = document.getElementById('location-card');
      const cardTitle = document.getElementById('card-title');
      const cardBadge = document.getElementById('card-badge');
      const cardId = document.getElementById('card-id');
      const cardBuilding = document.getElementById('card-building');
      const cardCategory = document.getElementById('card-category');
      const cardAccess = document.getElementById('card-access');
      const cardVerif = document.getElementById('card-verif');
      const cardConnections = document.getElementById('card-connections');
      const cardAmenities = document.getElementById('card-amenities');
      const cardClose = document.getElementById('card-close');
      const btnFocusRoom = document.getElementById('btn-focus-room');
      const btnCardOrigin = document.getElementById('btn-card-origin');
      const btnCardDest = document.getElementById('btn-card-dest');
      const cardFeedback = document.getElementById('card-feedback');
      const hoverTooltip = document.getElementById('hover-tooltip');

      const cardNearby = document.getElementById('card-nearby');
      let selectedBuildingData = null;

      function computeNearbyHTML(ax, az, skipId) {{
        if (!cardNearby) return;
        cardNearby.innerHTML = '';
        const list = (DATA.locations || [])
          .filter(l => l.is_outdoor && l.id !== skipId)
          .map(l => ({{ loc: l, d: Math.hypot(l.pos.x - ax, l.pos.z - az) }}))
          .filter(item => item.d <= 115)
          .sort((a, b) => a.d - b.d)
          .slice(0, 4);
        list.forEach(item => {{
          const s = document.createElement('span');
          s.className = 'amenity-tag';
          s.innerText = item.loc.name.split('(')[0].trim() + ' (' + Math.round(item.d) + 'm)';
          cardNearby.appendChild(s);
        }});
      }}

      function updateSelectionHalo() {{
        if (selectedNode) {{
          const loc = selectedNode.userData.locationData;
          const fl = loc.floor;
          const extraY = (fl >= 0 && fl < 5) ? fetFloorGroups[fl].position.y : 0.0;
          selectionHalo.position.set(loc.pos.x, loc.pos.y + extraY + 0.18, loc.pos.z);
          selectionHalo.scale.set(1, 1, 1);
          selectionHalo.visible = true;
          return;
        }}
        if (selectedBuildingData) {{
          selectionHalo.position.set(selectedBuildingData.center_x || 0, 0.25, selectedBuildingData.center_z || 0);
          const sc = Math.max(2.5, ((selectedBuildingData.width || 30) * 0.55) / 3.5);
          selectionHalo.scale.set(sc, sc, 1);
          selectionHalo.visible = true;
          return;
        }}
        selectionHalo.visible = false;
      }}

      cardClose.addEventListener('click', () => {{
        locationCard.classList.add('hidden');
        selectedNode = null;
        selectedBuildingData = null;
        updateSelectionHalo();
      }});

      function showBuildingCard(bld) {{
        if (!bld) return;
        selectedNode = null;
        selectedBuildingData = bld;
        cardBadge.innerText = bld.indoor_navigation_supported ? 'Tier 1 · 5-Floor Indoor' : ('Tier ' + (bld.tier || 2) + ' Exterior');
        cardBadge.style.color = bld.indoor_navigation_supported ? '#35D99A' : '#F5B942';
        cardTitle.innerText = bld.name;
        cardId.innerText = bld.primary_node_id || bld.id;
        cardBuilding.innerText = (bld.floors || 1) + ' Floor(s) · ' + (bld.indoor_navigation_supported ? 'Indoor Nav Ready' : 'Outdoor Entrance Only');
        cardCategory.innerText = (bld.category || 'Building').toUpperCase();
        const arch = bld.phase18_architecture || {{}};
        const accStatus = arch.accessibility_status || {{}};
        if (accStatus.ramp_verification) {{
          cardAccess.innerText = 'Schematic Ramp (UNVERIFIED Physical Audit)';
          cardAccess.style.color = '#F5B942';
        }} else {{
          cardAccess.innerText = 'Exterior Approach Accessible';
          cardAccess.style.color = '#35D99A';
        }}
        if (cardVerif) {{
          const extraStatus = (arch.interior_layout && arch.interior_layout.interior_verification)
            ? ' · Interior: APPROXIMATE'
            : '';
          cardVerif.innerText = (bld.verification_status || 'IMAGE_DERIVED') + ' (' + (bld.confidence_level || 'Moderate') + ')' + extraStatus;
        }}
        cardConnections.innerText = (bld.entrance_node_ids || [bld.id]).length + ' verified entrance(s)';
        cardAmenities.innerHTML = '';
        const span = document.createElement('span');
        span.className = 'amenity-tag';
        span.innerText = bld.description || bld.short_label || bld.name;
        cardAmenities.appendChild(span);
        if (accStatus.ramp_verification) {{
          const rampTag = document.createElement('span');
          rampTag.className = 'amenity-tag';
          rampTag.style.borderColor = 'rgba(245, 185, 66, 0.55)';
          rampTag.innerText = accStatus.ramp_verification;
          cardAmenities.appendChild(rampTag);
        }}
        computeNearbyHTML(bld.center_x || 0, bld.center_z || 0, bld.primary_node_id || bld.id);
        if (cardFeedback) cardFeedback.style.display = 'none';
        locationCard.classList.remove('hidden');
        updateSelectionHalo();
      }}

      function showLocationCard(mesh) {{
        if (!mesh) return;
        selectedBuildingData = null;
        const loc = mesh.userData.locationData;
        cardBadge.innerText = loc.floor_name;
        cardBadge.style.color = loc.floor === -1 ? '#35D99A' : (loc.floor === 0 ? '#10B981' : '#60A5FA');
        cardTitle.innerText = loc.name;
        cardId.innerText = loc.id;
        cardBuilding.innerText = loc.building;
        cardCategory.innerText = (loc.category || 'Facility').toUpperCase();
        cardAccess.innerText = loc.wheelchair_accessible ? 'Step-Free Accessible' : 'Stairs Navigation Required';
        cardAccess.style.color = loc.wheelchair_accessible ? '#35D99A' : '#F5B942';
        if (cardVerif) cardVerif.innerText = loc.verification_status || 'IMAGE_DERIVED';
        cardConnections.innerText = loc.connected_locations.length + ' connected pathways';

        cardAmenities.innerHTML = '';
        (loc.amenities || []).forEach(am => {{
          const span = document.createElement('span');
          span.className = 'amenity-tag';
          span.innerText = am;
          cardAmenities.appendChild(span);
        }});
        computeNearbyHTML(loc.pos.x, loc.pos.z, loc.id);
        if (cardFeedback) cardFeedback.style.display = 'none';

        locationCard.classList.remove('hidden');
        selectedNode = mesh;
        updateSelectionHalo();
      }}

      if (btnCardOrigin) {{
        btnCardOrigin.addEventListener('click', () => {{
          const tgt = selectedNode ? selectedNode.userData.locationData : selectedBuildingData;
          if (!tgt || !cardFeedback) return;
          const tid = tgt.primary_node_id || tgt.id;
          cardFeedback.style.display = 'block';
          cardFeedback.innerText = 'Origin highlighted: ' + tgt.name + ' (' + tid + '). Use 3D Route Planning panel to recalculate.';
        }});
      }}
      if (btnCardDest) {{
        btnCardDest.addEventListener('click', () => {{
          const tgt = selectedNode ? selectedNode.userData.locationData : selectedBuildingData;
          if (!tgt || !cardFeedback) return;
          const tid = tgt.primary_node_id || tgt.id;
          cardFeedback.style.display = 'block';
          cardFeedback.innerText = 'Destination highlighted: ' + tgt.name + ' (' + tid + '). Use 3D Route Planning panel to recalculate.';
        }});
      }}

      function focusOnActiveSelection() {{
        if (selectedNode) {{
          const loc = selectedNode.userData.locationData;
          const p = loc.pos;
          const extraY = (loc.floor >= 0 && loc.floor < 5) ? fetFloorGroups[loc.floor].position.y : 0.0;
          const t = new THREE.Vector3(p.x, p.y + extraY + 1, p.z);
          tweenCamera(getFramedCamPos(new THREE.Vector3(p.x + 24, p.y + extraY + 20, p.z + 28), t), t, 750);
          return true;
        }}
        if (selectedBuildingData) {{
          const cx = selectedBuildingData.center_x || 0;
          const cz = selectedBuildingData.center_z || 0;
          const t = new THREE.Vector3(cx, 6, cz);
          tweenCamera(getFramedCamPos(new THREE.Vector3(cx + 42, 42, cz + 52), t), t, 750);
          return true;
        }}
        return false;
      }}

      btnFocusRoom.addEventListener('click', () => {{
        focusOnActiveSelection();
      }});

      window.addEventListener('mousemove', (e) => {{
        const rect = canvas.getBoundingClientRect();
        mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
        mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

        raycaster.setFromCamera(mouse, camera);
        const intersects = raycaster.intersectObjects(interactiveLocations, false);

        if (intersects.length > 0) {{
          const hit = intersects[0].object;
          canvas.style.cursor = 'pointer';

          if (hoveredNode !== hit) {{
            if (hoveredNode) hoveredNode.material.color.copy(hoveredNode.userData.originalColor);
            hoveredNode = hit;
            hoveredNode.material.color.copy(hoveredNode.userData.hoverColor);
          }}

          hoverTooltip.style.display = 'block';
          hoverTooltip.style.left = e.clientX + 'px';
          hoverTooltip.style.top = e.clientY + 'px';
          hoverTooltip.innerText = hit.userData.locationData.name;
        }} else {{
          if (hoveredNode) {{
            hoveredNode.material.color.copy(hoveredNode.userData.originalColor);
            hoveredNode = null;
          }}
          const bldHits = raycaster.intersectObjects(buildingMeshes, true);
          if (bldHits.length > 0 && bldHits[0].object.userData.parentBuildingGroup) {{
            canvas.style.cursor = 'pointer';
            const bData = bldHits[0].object.userData.parentBuildingGroup.userData.buildingData;
            hoverTooltip.style.display = 'block';
            hoverTooltip.style.left = e.clientX + 'px';
            hoverTooltip.style.top = e.clientY + 'px';
            hoverTooltip.innerText = '🏛️ ' + bData.name + (bData.indoor_navigation_supported ? ' (Indoor Nav)' : ' (Exterior)');
          }} else {{
            canvas.style.cursor = 'default';
            hoverTooltip.style.display = 'none';
          }}
        }}
      }});

      function handleScenePick(clientX, clientY) {{
        const rect = canvas.getBoundingClientRect();
        mouse.x = ((clientX - rect.left) / rect.width) * 2 - 1;
        mouse.y = -((clientY - rect.top) / rect.height) * 2 + 1;
        raycaster.setFromCamera(mouse, camera);
        const intersects = raycaster.intersectObjects(interactiveLocations, false);
        if (intersects.length > 0) {{
          showLocationCard(intersects[0].object);
          return;
        }}
        const bldHits = raycaster.intersectObjects(buildingMeshes, true);
        if (bldHits.length > 0 && bldHits[0].object.userData.parentBuildingGroup) {{
          showBuildingCard(bldHits[0].object.userData.parentBuildingGroup.userData.buildingData);
        }}
      }}

      window.addEventListener('click', (e) => {{
        if (e.target !== canvas) return;
        handleScenePick(e.clientX, e.clientY);
      }});

      // Touch tap raycasting without hover dependency on mobile devices
      let touchStartPt = null;
      canvas.addEventListener('touchstart', (e) => {{
        if (e.touches && e.touches.length === 1) {{
          touchStartPt = {{ x: e.touches[0].clientX, y: e.touches[0].clientY }};
        }} else {{
          touchStartPt = null;
        }}
      }}, {{ passive: true }});
      canvas.addEventListener('touchend', (e) => {{
        if (!touchStartPt || !e.changedTouches || e.changedTouches.length !== 1) return;
        const dx = e.changedTouches[0].clientX - touchStartPt.x;
        const dy = e.changedTouches[0].clientY - touchStartPt.y;
        touchStartPt = null;
        if (Math.hypot(dx, dy) < 12) {{
          handleScenePick(e.changedTouches[0].clientX, e.changedTouches[0].clientY);
        }}
      }}, {{ passive: true }});

      // Subtle pre-highlight & initial framing from synchronized 2D/Explorer target if set
      const initFocusId = DATA.config && (DATA.config.focus_target_id || DATA.config.selected_location_id);
      const isExplicitFocus = !!(DATA.config && DATA.config.explicit_focus) && !(DATA.first_person_navigation && DATA.first_person_navigation.auto_enter_fpp);
      if (initFocusId && locationMeshMap[initFocusId]) {{
        selectedNode = locationMeshMap[initFocusId];
        updateSelectionHalo();
        if (isExplicitFocus) {{
          showLocationCard(selectedNode);
          requestAnimationFrame(() => focusOnActiveSelection());
        }}
      }} else if (initFocusId && buildingGroupMap[initFocusId]) {{
        selectedBuildingData = buildingGroupMap[initFocusId].userData.buildingData;
        updateSelectionHalo();
        if (isExplicitFocus) {{
          showBuildingCard(selectedBuildingData);
          requestAnimationFrame(() => focusOnActiveSelection());
        }}
      }}

      // 12. Camera Tweens, Responsive Framing & Exploded Transitions
      function tweenCamera(targetPos, targetLookAt, duration = 700) {{
        const actualDur = isReducedMotion ? 0 : duration;
        if (actualDur <= 0) {{
          camera.position.copy(targetPos);
          controls.target.copy(targetLookAt);
          controls.update();
          needsLabelUpdate = true;
          return;
        }}
        const startPos = camera.position.clone();
        const startTarget = controls.target.clone();
        const startTime = performance.now();

        function animateCam(now) {{
          const elapsed = now - startTime;
          const progress = Math.min(elapsed / actualDur, 1.0);
          const ease = 0.5 - Math.cos(progress * Math.PI) / 2;

          camera.position.lerpVectors(startPos, targetPos, ease);
          controls.target.lerpVectors(startTarget, targetLookAt, ease);
          controls.update();

          if (progress < 1.0) requestAnimationFrame(animateCam);
          else needsLabelUpdate = true;
        }}
        requestAnimationFrame(animateCam);
      }}

      function setActiveBtnInGroup(targetBtn) {{
        if (!targetBtn || !targetBtn.parentElement) return;
        targetBtn.parentElement.querySelectorAll('.hud-btn').forEach(b => b.classList.remove('active'));
        targetBtn.classList.add('active');
        if (typeof fppState !== 'undefined' && targetBtn.id && !['btn-cam-fpp', 'btn-cam-tpp', 'btn-cam-follow-route'].includes(targetBtn.id)) {{
          if (fppState.mode === 'first_person' || fppState.mode === 'third_person') {{
            fppState.mode = 'overview';
            controls.enabled = true;
            if (camera.fov !== fppState.defaultFov) {{
              camera.fov = fppState.defaultFov;
              camera.updateProjectionMatrix();
            }}
            if (typeof fppHud !== 'undefined' && fppHud) fppHud.classList.remove('visible');
            if (typeof navigatorRig !== 'undefined' && navigatorRig.fpHandsGroup) navigatorRig.fpHandsGroup.visible = false;
            if (typeof navigatorRig !== 'undefined' && navigatorRig.bodyGroup) navigatorRig.bodyGroup.visible = fppTrackRaw.length > 1;
          }}
        }}
        if (typeof canteenAuditPill !== 'undefined' && canteenAuditPill && targetBtn.id && !targetBtn.id.includes('canteen')) {{
          canteenAuditPill.style.display = 'none';
          if (typeof canteenCutawayActive !== 'undefined' && canteenCutawayActive && typeof toggleCanteenCutaway === 'function') {{
            toggleCanteenCutaway(false);
          }}
        }}
      }}

      // Camera Presets (Campus Overview + Architectural + Facility Quick Focus)
      const btnCamOverview = document.getElementById('btn-cam-overview');
      if (btnCamOverview) {{
        btnCamOverview.addEventListener('click', (e) => {{
          setActiveBtnInGroup(e.target);
          outdoorGroup.visible = true;
          fetBuildingGroup.visible = true;
          isCameraFollowingNav = false;
          if (btnNavFollow) btnNavFollow.classList.remove('active');
          tweenCamera(getFramedCamPos(defaultBaseCam, defaultTarget), defaultTarget);
        }});
      }}

      const btnCamIso = document.getElementById('btn-cam-iso');
      if (btnCamIso) {{
        btnCamIso.addEventListener('click', (e) => {{
          setActiveBtnInGroup(e.target);
          isCameraFollowingNav = false;
          if (btnNavFollow) btnNavFollow.classList.remove('active');
          tweenCamera(getFramedCamPos(fetBaseCamVec, fetTargetVec), fetTargetVec);
        }});
      }}

      const btnCamTop = document.getElementById('btn-cam-top');
      if (btnCamTop) {{
        btnCamTop.addEventListener('click', (e) => {{
          setActiveBtnInGroup(e.target);
          isCameraFollowingNav = false;
          const topTgt = new THREE.Vector3(24, 0, -4);
          tweenCamera(getFramedCamPos(new THREE.Vector3(24, 340, 2), topTgt), topTgt);
        }});
      }}

      const btnCamFront = document.getElementById('btn-cam-front');
      if (btnCamFront) {{
        btnCamFront.addEventListener('click', (e) => {{
          setActiveBtnInGroup(e.target);
          isCameraFollowingNav = false;
          const frTgt = new THREE.Vector3(10, 10, 0);
          tweenCamera(getFramedCamPos(new THREE.Vector3(10, 32, 165), frTgt), frTgt);
        }});
      }}

      const btnCamSide = document.getElementById('btn-cam-side');
      if (btnCamSide) {{
        btnCamSide.addEventListener('click', (e) => {{
          setActiveBtnInGroup(e.target);
          isCameraFollowingNav = false;
          const sdTgt = new THREE.Vector3(16, 10, -10);
          tweenCamera(getFramedCamPos(new THREE.Vector3(225, 48, -10), sdTgt), sdTgt);
        }});
      }}

      function bindQuickTargetCam(btnId, bldOrLocId, camOffset, targetY = 6) {{
        const btn = document.getElementById(btnId);
        if (!btn) return;
        btn.addEventListener('click', (e) => {{
          setActiveBtnInGroup(e.target);
          outdoorGroup.visible = true;
          fetBuildingGroup.visible = true;
          isCameraFollowingNav = false;
          if (btnNavFollow) btnNavFollow.classList.remove('active');
          setCanteenPillVisible(false);
          const bGrp = buildingGroupMap[bldOrLocId];
          const lMesh = locationMeshMap[bldOrLocId];
          let tx = 0, tz = 0;
          if (bGrp) {{
            tx = bGrp.position.x;
            tz = bGrp.position.z;
            showBuildingCard(bGrp.userData.buildingData);
          }} else if (lMesh) {{
            tx = lMesh.userData.locationData.pos.x;
            tz = lMesh.userData.locationData.pos.z;
            showLocationCard(lMesh);
          }}
          const t = new THREE.Vector3(tx, targetY, tz);
          tweenCamera(getFramedCamPos(new THREE.Vector3(tx + camOffset[0], camOffset[1], tz + camOffset[2]), t), t);
        }});
      }}

      const btnCamFet = document.getElementById('btn-cam-fet');
      if (btnCamFet) {{
        btnCamFet.addEventListener('click', (e) => {{
          setActiveBtnInGroup(e.target);
          isCameraFollowingNav = false;
          if (btnNavFollow) btnNavFollow.classList.remove('active');
          tweenCamera(getFramedCamPos(fetBaseCamVec, fetTargetVec), fetTargetVec);
        }});
      }}
      bindQuickTargetCam('btn-cam-hostel', 'BLD_HOSTELS', [46, 44, 52], 7);
      bindQuickTargetCam('btn-cam-playground', 'OUT_SPORTS_PLAZA', [32, 34, 40], 2);
      const canteenAuditPill = document.getElementById('canteen-audit-pill');
      function setCanteenPillVisible(show) {{
        if (canteenAuditPill) canteenAuditPill.style.display = show ? 'block' : 'none';
      }}

      const btnCamCanteen = document.getElementById('btn-cam-canteen');
      if (btnCamCanteen) {{
        btnCamCanteen.addEventListener('click', (e) => {{
          setActiveBtnInGroup(e.target);
          outdoorGroup.visible = true;
          fetBuildingGroup.visible = true;
          isCameraFollowingNav = false;
          if (btnNavFollow) btnNavFollow.classList.remove('active');
          toggleCanteenCutaway(false);
          if (locationCard) locationCard.classList.add('hidden');
          if (typeof navCard !== 'undefined' && navCard) navCard.classList.add('hidden');
          setCanteenPillVisible(true);
          const tgt = new THREE.Vector3(65, 3.2, 24);
          tweenCamera(getFramedCamPos(new THREE.Vector3(58, 17, 50), tgt), tgt);
        }});
      }}

      const btnCamCanteenEntrance = document.getElementById('btn-cam-canteen-entrance');
      if (btnCamCanteenEntrance) {{
        btnCamCanteenEntrance.addEventListener('click', (e) => {{
          setActiveBtnInGroup(e.target);
          outdoorGroup.visible = true;
          fetBuildingGroup.visible = true;
          isCameraFollowingNav = false;
          if (btnNavFollow) btnNavFollow.classList.remove('active');
          toggleCanteenCutaway(false);
          if (locationCard) locationCard.classList.add('hidden');
          if (typeof navCard !== 'undefined' && navCard) navCard.classList.add('hidden');
          setCanteenPillVisible(true);
          const tgt = new THREE.Vector3(56.2, 1.9, 32.2);
          tweenCamera(getFramedCamPos(new THREE.Vector3(46.5, 7.6, 46.5), tgt), tgt);
        }});
      }}

      function focusCanteenInteriorPreset(btnEl, camVec, lookVec) {{
        setActiveBtnInGroup(btnEl);
        outdoorGroup.visible = true;
        fetBuildingGroup.visible = true;
        isCameraFollowingNav = false;
        if (btnNavFollow) btnNavFollow.classList.remove('active');
        toggleCanteenCutaway(true);
        if (locationCard) locationCard.classList.add('hidden');
        if (typeof navCard !== 'undefined' && navCard) navCard.classList.add('hidden');
        setCanteenPillVisible(true);
        tweenCamera(getFramedCamPos(camVec, lookVec), lookVec);
      }}

      const btnCanteenInterior = document.getElementById('btn-cam-canteen-interior');
      if (btnCanteenInterior) {{
        btnCanteenInterior.addEventListener('click', (e) => {{
          focusCanteenInteriorPreset(e.target, new THREE.Vector3(65, 22, 36), new THREE.Vector3(65, 2.0, 20));
        }});
      }}
      const btnCanteenDining = document.getElementById('btn-cam-canteen-dining');
      if (btnCanteenDining) {{
        btnCanteenDining.addEventListener('click', (e) => {{
          focusCanteenInteriorPreset(e.target, new THREE.Vector3(58, 12.5, 32.5), new THREE.Vector3(63.5, 1.4, 21.8));
        }});
      }}
      const btnCanteenCounter = document.getElementById('btn-cam-canteen-counter');
      if (btnCanteenCounter) {{
        btnCanteenCounter.addEventListener('click', (e) => {{
          focusCanteenInteriorPreset(e.target, new THREE.Vector3(65, 10.2, 27.2), new THREE.Vector3(65, 2.2, 13.8));
        }});
      }}

      const btnCanteenCutaway = document.getElementById('btn-canteen-cutaway');
      if (btnCanteenCutaway) {{
        btnCanteenCutaway.addEventListener('click', () => {{
          toggleCanteenCutaway();
        }});
      }}

      const btnDoorsToggle = document.getElementById('btn-doors-toggle');
      if (btnDoorsToggle) {{
        btnDoorsToggle.addEventListener('click', (e) => {{
          targetDoorsOpen = targetDoorsOpen > 0.5 ? 0.0 : 1.0;
          e.target.classList.toggle('active', targetDoorsOpen > 0.5);
          if (isReducedMotion) {{
            doorsOpenProgress = targetDoorsOpen;
            animatedDoorsList.forEach(p => {{
              p.rotation.y = (p.userData.baseRotY || 0) + (p.userData.openAngle || 1.1) * doorsOpenProgress;
            }});
          }}
        }});
      }}

      document.querySelectorAll('.lighting-preset-btn').forEach(btn => {{
        btn.addEventListener('click', () => {{
          applyLightingPreset(btn.dataset.lighting || 'afternoon', {{ scene, sunLight, hemiLight, ambientLight, renderer }});
        }});
      }});

      const btnCamSelected = document.getElementById('btn-cam-selected');
      if (btnCamSelected) {{
        btnCamSelected.addEventListener('click', (e) => {{
          setActiveBtnInGroup(e.target);
          isCameraFollowingNav = false;
          if (!focusOnActiveSelection()) {{
            tweenCamera(getFramedCamPos(defaultBaseCam, defaultTarget), defaultTarget);
          }}
        }});
      }}

      let isAutoRotating = false;
      const btnCamRotate = document.getElementById('btn-cam-rotate');
      if (btnCamRotate) {{
        btnCamRotate.addEventListener('click', (e) => {{
          isAutoRotating = isReducedMotion ? false : !isAutoRotating;
          controls.autoRotate = isAutoRotating;
          controls.autoRotateSpeed = 0.9;
          e.target.classList.toggle('active', isAutoRotating);
        }});
      }}

      function setLiveCameraMode(mode, triggerBtn) {{
        liveCameraMode = mode || 'free';
        if (triggerBtn) setActiveBtnInGroup(triggerBtn);
        isCameraFollowingNav = (liveCameraMode === 'follow_route');
        if (btnNavFollow) btnNavFollow.classList.toggle('active', isCameraFollowingNav);
        if (liveCameraMode !== 'free') {{
          isAutoRotating = false;
          controls.autoRotate = false;
          if (btnCamRotate) btnCamRotate.classList.remove('active');
          if (locationCard) locationCard.classList.add('hidden');
        }}
        if (liveCameraMode === 'follow_user') {{
          const targetPt = liveUserBeaconGroup
            ? liveUserBeaconGroup.position.clone()
            : (navAvatarGroup ? navAvatarGroup.position.clone() : defaultTarget.clone());
          const offset = new THREE.Vector3(28, 36, 40);
          tweenCamera(getFramedCamPos(targetPt.clone().add(offset), targetPt), targetPt.clone().add(new THREE.Vector3(0, 1.5, 0)), 650);
        }} else if (liveCameraMode === 'dest') {{
          const destPt = (navWaypoints && navWaypoints.length > 0)
            ? getWaypointDynamicPos(navWaypoints[navWaypoints.length - 1])
            : defaultTarget.clone();
          tweenCamera(getFramedCamPos(destPt.clone().add(new THREE.Vector3(28, 32, 38)), destPt), destPt.clone().add(new THREE.Vector3(0, 1.5, 0)), 650);
        }}
      }}

      const btnCamFollowUser = document.getElementById('btn-cam-follow-user');
      const btnCamFollowRoute = document.getElementById('btn-cam-follow-route');
      const btnCamDest = document.getElementById('btn-cam-dest');
      const btnCamFree = document.getElementById('btn-cam-free');
      if (btnCamFollowUser) btnCamFollowUser.addEventListener('click', (e) => setLiveCameraMode('follow_user', e.currentTarget));
      if (btnCamFollowRoute) btnCamFollowRoute.addEventListener('click', (e) => setLiveCameraMode('follow_route', e.currentTarget));
      if (btnCamDest) btnCamDest.addEventListener('click', (e) => setLiveCameraMode('dest', e.currentTarget));
      if (btnCamFree) btnCamFree.addEventListener('click', (e) => setLiveCameraMode('free', e.currentTarget));

      const btnCamFit = document.getElementById('btn-cam-fit');
      if (btnCamFit) {{
        btnCamFit.addEventListener('click', (e) => {{
          setActiveBtnInGroup(e.target);
          isCameraFollowingNav = false;
          if (btnNavFollow) btnNavFollow.classList.remove('active');
          if (isExploded) {{
            const expTgt = new THREE.Vector3(0, 2.0 * currentExplodeGap + 8, 0);
            tweenCamera(getFramedCamPos(new THREE.Vector3(82, 64 + currentExplodeGap * 2.2, 110), expTgt), expTgt);
          }} else if (activeFloorFilter >= 0) {{
            const flTgt = new THREE.Vector3(0, floorElevations[activeFloorFilter] + 1.5, 0);
            tweenCamera(getFramedCamPos(new THREE.Vector3(46, floorElevations[activeFloorFilter] + 24, 52), flTgt), flTgt);
          }} else if (!outdoorGroup.visible) {{
            tweenCamera(getFramedCamPos(fetBaseCamVec, fetTargetVec), fetTargetVec);
          }} else {{
            tweenCamera(getFramedCamPos(defaultBaseCam, defaultTarget), defaultTarget);
          }}
        }});
      }}

      const btnCamReset = document.getElementById('btn-cam-reset');
      if (btnCamReset) {{
        btnCamReset.addEventListener('click', () => {{
          if (btnCamOverview) setActiveBtnInGroup(btnCamOverview);
          outdoorGroup.visible = true;
          fetBuildingGroup.visible = true;
          isCameraFollowingNav = false;
          if (btnNavFollow) btnNavFollow.classList.remove('active');
          tweenCamera(getFramedCamPos(defaultBaseCam, defaultTarget), defaultTarget);
        }});
      }}

      // Interactive Legend Layer Toggles (Phase 16)
      [
        ['toggle-layer-stepfree', 'stepfree'],
        ['toggle-layer-ramp', 'ramp'],
        ['toggle-layer-elevator', 'elevator'],
        ['toggle-layer-stairs', 'stairs'],
        ['toggle-layer-blocked', 'blocked']
      ].forEach(([domId, layerKey]) => {{
        const el = document.getElementById(domId);
        if (el) {{
          el.addEventListener('click', () => {{
            const list = pathwayMeshes[layerKey] || [];
            const currentlyOff = el.classList.toggle('layer-off');
            list.forEach(m => {{ m.visible = !currentlyOff; }});
          }});
        }}
      }});
      const legendRouteToggle = document.getElementById('legend-route');
      if (legendRouteToggle) {{
        legendRouteToggle.addEventListener('click', () => {{
          const off = legendRouteToggle.classList.toggle('layer-off');
          routeGroup.visible = !off;
        }});
      }}

      // Smooth Exploded View State & Adjustable Separation
      let isExploded = false;
      let currentExplodeGap = 14.0;
      const targetFloorY = [0, 0, 0, 0, 0];
      const explodeSliderWrap = document.getElementById('explode-slider-wrap');
      const explodeGapSlider = document.getElementById('explode-gap-slider');
      const explodeGapVal = document.getElementById('explode-gap-val');

      function applyFloorTargets(snapImmediate = false) {{
        for (let fl = 0; fl < 5; fl++) {{
          targetFloorY[fl] = isExploded ? fl * currentExplodeGap : 0.0;
          if (snapImmediate || isReducedMotion) {{
            fetFloorGroups[fl].position.y = targetFloorY[fl];
          }}
        }}
        if (explodeSliderWrap) {{
          explodeSliderWrap.style.display = isExploded ? 'inline-flex' : 'none';
        }}
        const maxElev = 26.0 + (isExploded ? 4 * currentExplodeGap : 0.0);
        elevShaft.scale.y = maxElev;
        elevShaft.position.y = maxElev / 2;
        elevCornerCols.forEach(c => {{
          c.scale.y = maxElev;
          c.position.y = maxElev / 2;
        }});
        stairShaftMeshes.forEach(s => {{
          s.scale.y = maxElev;
          s.position.y = maxElev / 2;
        }});
        if (snapImmediate || isReducedMotion) {{
          rebuildRouteGeometry();
          updateSelectionHalo();
        }}
      }}

      function resetFloorPositions() {{
        isExploded = false;
        for (let fl = 0; fl < 5; fl++) {{
          fetFloorGroups[fl].visible = true;
        }}
        verticalConnectorsGroup.visible = true;
        guideRodsGroup.visible = false;
        applyFloorTargets(isReducedMotion);
      }}

      if (explodeGapSlider) {{
        explodeGapSlider.addEventListener('input', (e) => {{
          currentExplodeGap = parseFloat(e.target.value) || 14.0;
          if (explodeGapVal) explodeGapVal.innerText = Math.round(currentExplodeGap) + 'm';
          if (isExploded) {{
            applyFloorTargets(true);
            const expTgt = new THREE.Vector3(0, 2.0 * currentExplodeGap + 8, 0);
            tweenCamera(getFramedCamPos(new THREE.Vector3(78, 62 + currentExplodeGap * 2.2, 102), expTgt), expTgt, 350);
          }}
        }});
      }}

      // Campus Area Domain Modes
      const btnModeAll = document.getElementById('btn-mode-all');
      if (btnModeAll) {{
        btnModeAll.addEventListener('click', (e) => {{
          setActiveBtnInGroup(e.target);
          outdoorGroup.visible = true;
          fetBuildingGroup.visible = true;
          activeFloorFilter = -1;
          resetFloorPositions();
          tweenCamera(getFramedCamPos(defaultBaseCam, defaultTarget), defaultTarget);
          needsLabelUpdate = true;
        }});
      }}

      const btnModeOutdoor = document.getElementById('btn-mode-outdoor');
      if (btnModeOutdoor) {{
        btnModeOutdoor.addEventListener('click', (e) => {{
          setActiveBtnInGroup(e.target);
          outdoorGroup.visible = true;
          fetBuildingGroup.visible = true;
          activeFloorFilter = -1;
          tweenCamera(getFramedCamPos(defaultBaseCam, defaultTarget), defaultTarget);
          needsLabelUpdate = true;
        }});
      }}

      const btnModeFet = document.getElementById('btn-mode-fet');
      if (btnModeFet) {{
        btnModeFet.addEventListener('click', (e) => {{
          setActiveBtnInGroup(e.target);
          outdoorGroup.visible = false;
          fetBuildingGroup.visible = true;
          activeFloorFilter = -1;
          tweenCamera(getFramedCamPos(fetBaseCamVec, fetTargetVec), fetTargetVec);
          needsLabelUpdate = true;
        }});
      }}

      // Cutaway Interior View Toggle
      let isCutawayActive = false;
      const btnViewCutaway = document.getElementById('btn-view-cutaway');
      if (btnViewCutaway) {{
        btnViewCutaway.addEventListener('click', (e) => {{
          isCutawayActive = !isCutawayActive;
          e.target.classList.toggle('active', isCutawayActive);
          exteriorCurtainWalls.forEach(w => {{
            w.visible = true;
            w.material.opacity = isCutawayActive ? 0.05 : 0.20;
          }});
          if (fetRoofTrim) {{
            fetRoofTrim.visible = !isCutawayActive;
          }}
          upperSlabMat.transparent = isCutawayActive;
          upperSlabMat.opacity = isCutawayActive ? 0.34 : 1.0;
          upperSlabMat.depthWrite = !isCutawayActive;
          upperSlabMat.needsUpdate = true;
        }});
      }}

      const btnFlAll = document.getElementById('btn-fl-all');
      if (btnFlAll) {{
        btnFlAll.addEventListener('click', (e) => {{
          setActiveBtnInGroup(e.target);
          activeFloorFilter = -1;
          resetFloorPositions();
          tweenCamera(getFramedCamPos(defaultBaseCam, defaultTarget), defaultTarget);
          needsLabelUpdate = true;
        }});
      }}

      const btnFlExploded = document.getElementById('btn-fl-exploded');
      if (btnFlExploded) {{
        btnFlExploded.addEventListener('click', (e) => {{
          setActiveBtnInGroup(e.target);
          isExploded = true;
          activeFloorFilter = -1;
          for (let fl = 0; fl < 5; fl++) fetFloorGroups[fl].visible = true;
          verticalConnectorsGroup.visible = true;
          guideRodsGroup.visible = true;
          applyFloorTargets(isReducedMotion);
          const expTgt = new THREE.Vector3(0, 2.0 * currentExplodeGap + 8, 0);
          tweenCamera(getFramedCamPos(new THREE.Vector3(80, 64 + currentExplodeGap * 2.2, 108), expTgt), expTgt);
          needsLabelUpdate = true;
        }});
      }}

      for (let fl = 0; fl < 5; fl++) {{
        const btnFl = document.getElementById('btn-fl-' + fl);
        if (btnFl) {{
          btnFl.addEventListener('click', (e) => {{
            setActiveBtnInGroup(e.target);
            isExploded = false;
            activeFloorFilter = fl;
            for (let f = 0; f < 5; f++) {{
              fetFloorGroups[f].visible = (f === fl);
              targetFloorY[f] = 0;
              fetFloorGroups[f].position.y = 0;
            }}
            if (explodeSliderWrap) explodeSliderWrap.style.display = 'none';
            verticalConnectorsGroup.visible = true;
            guideRodsGroup.visible = false;
            const flTgt = new THREE.Vector3(0, floorElevations[fl] + 1.5, 0);
            tweenCamera(getFramedCamPos(new THREE.Vector3(46, floorElevations[fl] + 24, 52), flTgt), flTgt);
            rebuildRouteGeometry();
            updateSelectionHalo();
            needsLabelUpdate = true;
          }});
        }}
      }}

      // Route Animation Controls
      const btnAnimToggle = document.getElementById('btn-anim-toggle');
      if (btnAnimToggle) {{
        btnAnimToggle.addEventListener('click', (e) => {{
          isRouteAnimating = !isRouteAnimating;
          e.target.classList.toggle('active', isRouteAnimating);
        }});
      }}

      const btnLabelsToggle = document.getElementById('btn-labels-toggle');
      if (btnLabelsToggle) {{
        btnLabelsToggle.addEventListener('click', (e) => {{
          isSmartLabelsOn = !isSmartLabelsOn;
          e.target.classList.toggle('active', isSmartLabelsOn);
          updateSmartLabels();
        }});
      }}

      controls.addEventListener('change', () => {{
        needsLabelUpdate = true;
      }});
      controls.addEventListener('start', () => {{
        if (liveCameraMode !== 'free') {{
          liveCameraMode = 'free';
          isCameraFollowingNav = false;
          if (btnNavFollow) btnNavFollow.classList.remove('active');
          if (btnCamFree) setActiveBtnInGroup(btnCamFree);
        }}
      }});

      updateSmartLabels();

      // 13. Animation Loop & Resize
      function onWindowResize() {{
        camera.aspect = getViewportAspect();
        camera.updateProjectionMatrix();
        renderer.setSize(container.clientWidth, container.clientHeight);
        needsLabelUpdate = true;
      }}
      window.addEventListener('resize', onWindowResize);

/*__FIRST_PERSON_JS__*/

      const clock = new THREE.Clock();
      let animFrameId = null;

      function animate() {{
        animFrameId = requestAnimationFrame(animate);
        const delta = Math.min(0.08, clock.getDelta());
        const isOrbitCam = (typeof fppState === 'undefined') || (fppState.mode !== 'first_person' && fppState.mode !== 'third_person');
        if (isOrbitCam) {{
          controls.update();
          clampCameraBounds(camera, controls);
        }}

        const time = clock.getElapsedTime();
        if (typeof updateFppPerFrame === 'function') {{
          updateFppPerFrame(delta, time);
        }}

        // Smooth architectural door open/close swing animation
        if (Math.abs(targetDoorsOpen - doorsOpenProgress) > 0.004) {{
          doorsOpenProgress += (targetDoorsOpen - doorsOpenProgress) * Math.min(1.0, delta * 5.5);
          animatedDoorsList.forEach(p => {{
            p.rotation.y = (p.userData.baseRotY || 0) + (p.userData.openAngle || 1.1) * doorsOpenProgress;
          }});
        }}

        // Smooth vertical Explode/Assemble floor transitions
        let floorMoved = false;
        for (let fl = 0; fl < 5; fl++) {{
          const diff = targetFloorY[fl] - fetFloorGroups[fl].position.y;
          if (Math.abs(diff) > 0.04) {{
            fetFloorGroups[fl].position.y += diff * Math.min(1.0, delta * 7.5);
            floorMoved = true;
          }} else if (diff !== 0) {{
            fetFloorGroups[fl].position.y = targetFloorY[fl];
            floorMoved = true;
          }}
        }}
        if (floorMoved) {{
          rebuildRouteGeometry();
          updateSelectionHalo();
          allLabelSprites.forEach(sp => {{
            const fl = sp.userData.floor;
            sp.position.y = sp.userData.baseY + ((fl >= 0 && fl < 5) ? fetFloorGroups[fl].position.y : 0);
          }});
          needsLabelUpdate = true;
        }}

        if (needsLabelUpdate) {{
          updateSmartLabels();
          needsLabelUpdate = false;
        }}

        // Animate floating gems & selection halo (skipped when Reduced Motion enabled)
        if (!isReducedMotion) {{
          interactiveLocations.forEach(mesh => {{
            if (mesh.userData.gem) {{
              mesh.userData.gem.rotation.y += delta * 1.4;
              mesh.userData.gem.position.y = (mesh.userData.boxHeight / 2) + 0.65 + Math.sin(time * 2.2 + mesh.userData.locationData.pos.x) * 0.1;
            }}
          }});
          if (selectionHalo.visible) {{
            const s = 1.0 + Math.sin(time * 3.5) * 0.08;
            selectionHalo.scale.set(s, s, 1);
          }}
        }}

        // Animate Elevator Cab in Vertical Shaft (defer to active FPP cab height & slide doors)
        if (typeof updateElevatorDoorsAnimation === 'function') {{
          updateElevatorDoorsAnimation(delta);
        }}
        if (elevatorCab) {{
          const inFppCab = (typeof fppState !== 'undefined') && (fppState.mode === 'first_person' || fppState.mode === 'third_person') && (fppTrackRaw && fppTrackRaw.length > 1);
          if (!inFppCab) {{
            if (navAvatarGroup && navSteps && navSteps[currentNavStepIndex] && navSteps[currentNavStepIndex].has_elevator) {{
              elevatorCab.position.y = navAvatarGroup.position.y;
            }} else if (!isReducedMotion) {{
              elevatorCab.position.y = 2.0 + (Math.sin(time * 0.7) + 1.0) * (10.0 + (isExploded ? 2.0 * currentExplodeGap : 0.0));
            }}
          }}
        }}

        // Animate Real-Time Navigation Avatar Marker along backend waypoints
        if (navAvatarGroup && navWaypoints.length > 1) {{
          if (navRingMesh && !isReducedMotion) {{
            const ringScale = 1.0 + Math.sin(time * 4.0) * 0.14;
            navRingMesh.scale.set(ringScale, ringScale, 1.0);
          }}

          if (isNavigationActive && !hasArrivedAtDestination && isRouteAnimating) {{
            navStepInterpolation += delta * 0.38 * animSpeedMultiplier;
            if (navStepInterpolation >= 1.0) {{
              navStepInterpolation = 0.0;
              currentNavStepIndex++;
              if (currentNavStepIndex >= navWaypoints.length - 1) {{
                currentNavStepIndex = navWaypoints.length - 1;
                hasArrivedAtDestination = true;
                isNavigationActive = false;
              }}
              updateNavHUD();
            }}

            const pStart = getWaypointDynamicPos(navWaypoints[currentNavStepIndex]);
            const pEnd = getWaypointDynamicPos(navWaypoints[Math.min(currentNavStepIndex + 1, navWaypoints.length - 1)]);

            navAvatarGroup.position.lerpVectors(pStart, pEnd, navStepInterpolation);

            if (navConeMesh) {{
              navConeMesh.lookAt(pEnd.x, navAvatarGroup.position.y + 0.75, pEnd.z);
            }}

            if (isCameraFollowingNav) {{
              const desiredTarget = navAvatarGroup.position.clone().add(new THREE.Vector3(0, 1.5, 0));
              controls.target.lerp(desiredTarget, 0.08);
            }}
          }} else {{
            const pCurr = getWaypointDynamicPos(navWaypoints[currentNavStepIndex]);
            const pNext = getWaypointDynamicPos(navWaypoints[Math.min(currentNavStepIndex + 1, navWaypoints.length - 1)]);
            if (hasArrivedAtDestination) {{
              navAvatarGroup.position.copy(getWaypointDynamicPos(navWaypoints[navWaypoints.length - 1]));
            }} else {{
              navAvatarGroup.position.lerpVectors(pCurr, pNext, navStepInterpolation);
            }}
          }}
        }}

        if (liveUserBeaconGroup && liveUserAccMesh && !isReducedMotion) {{
          const pScale = 1.0 + Math.sin(time * 2.8) * 0.06;
          liveUserAccMesh.scale.set(pScale, pScale, 1.0);
        }}
        if (liveNextWaypointHalo && !isReducedMotion) {{
          const nScale = 1.0 + Math.sin(time * 3.4) * 0.12;
          liveNextWaypointHalo.scale.set(nScale, nScale, 1.0);
        }}
        if (liveCameraMode === 'follow_user' && liveUserBeaconGroup) {{
          const uTarget = liveUserBeaconGroup.position.clone().add(new THREE.Vector3(0, 1.5, 0));
          controls.target.lerp(uTarget, 0.08);
        }}

        renderer.render(scene, camera);
        updatePerfTelemetry(delta, renderer);
      }}

      function shutdownTwinResources() {{
        if (typeof window.__FPP_CLEANUP === 'function') window.__FPP_CLEANUP();
        if (animFrameId !== null) {{
          cancelAnimationFrame(animFrameId);
          animFrameId = null;
        }}
        window.removeEventListener('resize', onWindowResize);
        disposeSceneResources(scene, renderer);
      }}
      window.addEventListener('beforeunload', shutdownTwinResources);
      window.addEventListener('pagehide', shutdownTwinResources);

      animate();
    }})();
  </script>
</body>
</html>"""
    html_code = html_code.replace("/*__PHASE18_ARCH_HELPERS__*/", get_phase18_architecture_js())
    html_code = html_code.replace("/*__FIRST_PERSON_CSS__*/", get_first_person_hud_css())
    html_code = html_code.replace("<!--__FIRST_PERSON_HUD__-->", get_first_person_hud_html())
    html_code = html_code.replace("/*__FIRST_PERSON_JS__*/", get_first_person_threejs_code())
    return html_code
