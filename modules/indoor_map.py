"""Advanced interactive indoor campus map and schematic navigation visualizer.

Provides multi-floor topological layouts, floor-by-floor filtering, cross-floor
elevator transitions, route highlighting, and real-time obstacle visualization.

DISCLAIMER:
Coordinates and node positions are schematic graph-layout coordinates designed
strictly for connectivity visualization and pathfinding demonstration. They do
not represent surveyed architectural CAD blueprints or surveyed physical dimensions.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Set, Tuple

import networkx as nx
import plotly.graph_objects as go

from modules.campus_map import CampusMap


def get_floors_in_campus(campus_map: CampusMap) -> List[int]:
    """Retrieve sorted list of all unique floor numbers present in the campus graph.

    Args:
        campus_map: CampusMap instance.

    Returns:
        Sorted list of integer floor levels (e.g. [0, 1]).
    """
    floors: Set[int] = set()
    for loc in campus_map.get_all_locations():
        fl = loc.get("floor")
        if fl is not None:
            try:
                floors.add(int(fl))
            except (ValueError, TypeError):
                pass
    return sorted(floors) if floors else [0]


def get_locations_for_floor(
    campus_map: CampusMap, floor: Optional[int] = None
) -> List[Dict[str, Any]]:
    """Retrieve locations filtered by floor level.

    Args:
        campus_map: CampusMap instance.
        floor: Target floor integer, or None to return all locations.

    Returns:
        List of location dictionaries.
    """
    all_locs = campus_map.get_all_locations()
    if floor is None:
        return all_locs
    return [loc for loc in all_locs if loc.get("floor") == floor]


def get_connections_for_floor(
    campus_map: CampusMap, floor: Optional[int] = None
) -> List[Dict[str, Any]]:
    """Retrieve connections (edges) filtered by floor.

    If floor is specified, only returns intra-floor connections where both
    endpoints reside on that floor. If floor is None, returns all connections
    including inter-floor elevator/stair links.

    Args:
        campus_map: CampusMap instance.
        floor: Optional floor number.

    Returns:
        List of dictionaries with source, destination, and edge attributes.
    """
    graph = campus_map.graph
    connections: List[Dict[str, Any]] = []

    for u, v, data in graph.edges(data=True):
        u_loc = campus_map.get_location(u)
        v_loc = campus_map.get_location(v)
        if not u_loc or not v_loc:
            continue

        u_floor = u_loc.get("floor")
        v_floor = v_loc.get("floor")

        if floor is not None:
            # Intra-floor connection
            if u_floor == floor and v_floor == floor:
                connections.append(
                    {"source": u, "destination": v, "is_cross_floor": False, **data}
                )
        else:
            is_cross = u_floor != v_floor
            connections.append(
                {"source": u, "destination": v, "is_cross_floor": is_cross, **data}
            )

    return connections


def detect_cross_floor_transitions(
    path: List[str], campus_map: CampusMap
) -> List[Dict[str, Any]]:
    """Analyze a planned route sequence to identify vertical floor transitions.

    Args:
        path: List of location IDs representing the route.
        campus_map: CampusMap instance.

    Returns:
        List of dictionaries detailing vertical transitions (elevator, stairs, etc.).
    """
    transitions: List[Dict[str, Any]] = []
    if not path or len(path) < 2:
        return transitions

    graph = campus_map.graph

    for i in range(len(path) - 1):
        u, v = path[i], path[i + 1]
        u_loc = campus_map.get_location(u) or {}
        v_loc = campus_map.get_location(v) or {}
        u_floor = u_loc.get("floor", 0)
        v_floor = v_loc.get("floor", 0)

        if u_floor != v_floor:
            edge_data = graph.get_edge_data(u, v) or {}
            has_elevator = bool(edge_data.get("has_elevator", False))
            has_stairs = bool(edge_data.get("has_stairs", False))

            if has_elevator:
                conn_type = "Elevator"
                icon = "🛗"
                guidance = (
                    f"Board the elevator at {u_loc.get('name', u)} (Floor {u_floor}) "
                    f"and exit on Floor {v_floor} at {v_loc.get('name', v)}."
                )
            elif has_stairs:
                conn_type = "Stairway"
                icon = "🪜"
                direction = "up" if v_floor > u_floor else "down"
                guidance = (
                    f"Take the stairs {direction} from {u_loc.get('name', u)} (Floor {u_floor}) "
                    f"to Floor {v_floor} ({v_loc.get('name', v)})."
                )
            else:
                conn_type = "Vertical Connector"
                icon = "↕️"
                guidance = f"Transition between Floor {u_floor} and Floor {v_floor}."

            transitions.append(
                {
                    "step_index": i + 1,
                    "from_id": u,
                    "to_id": v,
                    "from_name": u_loc.get("name", u),
                    "to_name": v_loc.get("name", v),
                    "from_floor": u_floor,
                    "to_floor": v_floor,
                    "connector_type": conn_type,
                    "icon": icon,
                    "wheelchair_accessible": bool(edge_data.get("wheelchair_accessible", False)),
                    "distance": float(edge_data.get("distance", 0.0)),
                    "estimated_time": float(edge_data.get("estimated_time", 0.0)),
                    "guidance": guidance,
                }
            )

    return transitions


def calculate_display_coordinates(
    campus_map: CampusMap, floor_filter: Optional[int] = None
) -> Dict[str, Tuple[float, float]]:
    """Compute schematic (X, Y) rendering coordinates for campus nodes.

    - When viewing a single floor (e.g. 0, 1, or outdoor -1), uses original node layout coordinates.
    - When viewing 'All Floors' on benchmark map, side-by-side plate separation is applied:
      Floor 0 appears on the left plate, and Floor 1 is offset to the right by X + 65.0.
    - When viewing 'All Floors' on JAIN digital twin, horizontal multi-plate separation is applied
      across outdoor grounds and 5 FET levels.
    - Missing coordinates are assigned deterministic fallback layout positions to ensure
      the visualizer never crashes.

    Args:
        campus_map: CampusMap instance.
        floor_filter: Specific floor integer, or None for All Floors side-by-side layout.

    Returns:
        Mapping of location_id to (display_x, display_y).
    """
    coords: Dict[str, Tuple[float, float]] = {}
    fallback_index = 0
    is_jain = len(campus_map.locations) > 20

    for loc in campus_map.get_all_locations():
        loc_id = loc["id"]
        raw_x = loc.get("x")
        raw_y = loc.get("y")
        try:
            floor = int(loc.get("floor", 0))
        except (ValueError, TypeError):
            floor = 0

        # Handle missing coordinates gracefully with fallback grid position
        if raw_x is None or raw_y is None:
            x_val = 10.0 + (fallback_index % 4) * 15.0
            y_val = 10.0 + (fallback_index // 4) * 15.0
            fallback_index += 1
        else:
            try:
                x_val = float(raw_x)
                y_val = float(raw_y)
            except (ValueError, TypeError):
                x_val = 10.0 + (fallback_index % 4) * 15.0
                y_val = 10.0 + (fallback_index // 4) * 15.0
                fallback_index += 1

        # Multi-floor side-by-side offset
        if is_jain:
            if floor_filter is None:
                offset_map = {-1: 0.0, 0: 255.0, 1: 375.0, 2: 495.0, 3: 615.0, 4: 735.0}
                display_x = x_val + offset_map.get(floor, 0.0)
            else:
                display_x = x_val
        else:
            if floor_filter is None and floor == 1:
                display_x = x_val + 65.0
            else:
                display_x = x_val

        display_y = y_val
        coords[loc_id] = (display_x, display_y)

    return coords


def _format_short_map_label(loc: Dict[str, Any]) -> str:
    """Create a concise, human-readable label for 2D map markers to minimize text overlap."""
    loc_id = str(loc.get("id", ""))
    name = str(loc.get("name", loc_id))
    # Strip verbose floor prefixes from names for concise map rendering
    for prefix in (
        "Ground Floor - ",
        "First Floor - ",
        "Second Floor - ",
        "Third Floor - ",
        "Fourth Floor - ",
        "Ground Floor ",
        "First Floor ",
        "Second Floor ",
        "Third Floor ",
        "Fourth Floor ",
    ):
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    if len(name) > 22:
        name = name[:20].rstrip() + "…"
    return name


def _compute_text_position(x: float, y: float, floor_filter: Optional[int]) -> str:
    """Distribute marker label anchors radially outward to prevent overlaps around central atrium."""
    if floor_filter is None:
        return "top center"
    if abs(y) < 6 and abs(x) >= 12:
        return "middle right" if x > 0 else "middle left"
    if y >= 15:
        if x < -4:
            return "top left"
        if x > 4:
            return "top right"
        return "top center"
    if y <= -15:
        if x < -4:
            return "bottom left"
        if x > 4:
            return "bottom right"
        return "bottom center"
    if x >= 0:
        return "top right" if y >= 0 else "bottom right"
    return "top left" if y >= 0 else "bottom left"


def _anchor_box(
    cx: float,
    cy: float,
    text: str,
    pos: str,
    span_x: float,
    span_y: float,
) -> Tuple[float, float, float, float]:
    """Compute approximate text bounding box (x0, y0, x1, y1) in plot coordinates for a Plotly textposition."""
    w = max(span_x * 0.06, min(span_x * 0.23, (len(text) + 2) * (span_x * 0.0072)))
    h = span_y * 0.056
    pad_x = span_x * 0.014
    pad_y = span_y * 0.024

    if "left" in pos:
        x1 = cx - pad_x
        x0 = x1 - w
    elif "right" in pos:
        x0 = cx + pad_x
        x1 = x0 + w
    else:
        x0 = cx - w / 2.0
        x1 = cx + w / 2.0

    if "top" in pos:
        y0 = cy + pad_y
        y1 = y0 + h
    elif "bottom" in pos:
        y1 = cy - pad_y
        y0 = y1 - h
    else:
        y0 = cy - h / 2.0
        y1 = cy + h / 2.0

    return (x0, y0, x1, y1)


def _boxes_overlap(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> bool:
    """Return True if two axis-aligned bounding boxes intersect."""
    return not (a[2] <= b[0] or a[0] >= b[2] or a[3] <= b[1] or a[1] >= b[3])


def _resolve_non_overlapping_labels(
    nodes: List[Dict[str, Any]],
    coords: Dict[str, Tuple[float, float]],
    category_icons: Dict[str, str],
    floor_filter: Optional[int],
    effective_show_all: bool,
    highlight_route: Optional[List[str]],
    selected_location_id: Optional[str],
    is_jain_map: bool,
) -> Tuple[Dict[str, str], Dict[str, str]]:
    """Assign collision-free label strings and Plotly textposition anchors across visible nodes."""
    route_list = highlight_route or []
    route_set = set(route_list)
    endpoint_set = {route_list[0], route_list[-1]} if len(route_list) >= 1 else set()

    if is_jain_map:
        if floor_filter is None:
            span_x, span_y = 885.0, 330.0
        elif floor_filter == -1:
            span_x, span_y = 267.0, 330.0
        else:
            span_x, span_y = 100.0, 83.0
    else:
        span_x, span_y = (135.0, 56.0) if floor_filter is None else (60.0, 47.0)

    placed_boxes: List[Tuple[float, float, float, float]] = []

    # Reserve marker dots slightly so labels avoid sitting on adjacent dots
    dot_rx = span_x * 0.011
    dot_ry = span_y * 0.018
    for nid in coords:
        if nid in {loc["id"] for loc in nodes}:
            mx, my = coords[nid]
            placed_boxes.append((mx - dot_rx, my - dot_ry, mx + dot_rx, my + dot_ry))

    # Reserve static header / zone label zones on JAIN map views
    if is_jain_map:
        if floor_filter is not None and floor_filter >= 0:
            static_centers = [
                (0.0, 36.5, span_x * 0.62, span_y * 0.07),
                (0.0, 30.5, span_x * 0.42, span_y * 0.055),
                (0.0, -36.5, span_x * 0.36, span_y * 0.055),
                (-27.0, 19.5, span_x * 0.16, span_y * 0.05),
                (27.0, 19.5, span_x * 0.16, span_y * 0.05),
                (0.0, -4.0, span_x * 0.28, span_y * 0.055),
            ]
        elif floor_filter is None:
            static_centers = [
                (40.0, -155.0, span_x * 0.22, span_y * 0.06),
                (255.0, 42.0, span_x * 0.12, span_y * 0.055),
                (375.0, 42.0, span_x * 0.12, span_y * 0.055),
                (495.0, 42.0, span_x * 0.12, span_y * 0.055),
                (615.0, 42.0, span_x * 0.12, span_y * 0.055),
                (735.0, 42.0, span_x * 0.14, span_y * 0.055),
            ]
        else:
            static_centers = [
                (35.0, -154.0, 95.0, 14.0),
                (-74.0, -148.0, 28.0, 18.0),
                (-62.0, 154.0, 56.0, 14.0),
                (0.0, 0.0, 36.0, 14.0),
            ]
        for sx, sy, sw, sh in static_centers:
            placed_boxes.append((sx - sw / 2.0, sy - sh / 2.0, sx + sw / 2.0, sy + sh / 2.0))

    # Reserve dedicated Origin/Destination pin label space so room labels don't collide with them
    for eid in endpoint_set:
        if eid in coords:
            ex, ey = coords[eid]
            placed_boxes.append(_anchor_box(ex, ey, "🏁 Destination", "bottom center", span_x, span_y))

    def _priority(loc: Dict[str, Any]) -> Tuple[int, str]:
        nid = loc["id"]
        cat = loc.get("category", "other").lower()
        if nid == selected_location_id:
            return (0, nid)
        if nid in endpoint_set:
            return (1, nid)
        if cat in ("gate", "ramp", "library", "auditorium", "entrance"):
            return (2, nid)
        if cat == "elevator":
            # In All-Floors overview, prioritize ground elevator badge cleanly over repeated upper shafts
            return (3 if (floor_filter is not None or loc.get("floor") == 0) else 6, nid)
        if nid in route_set or cat == "stairs":
            return (4, nid)
        return (5, nid)

    ordered = sorted(nodes, key=_priority)
    label_map: Dict[str, str] = {}
    pos_map: Dict[str, str] = {}
    anchors = [
        "top right",
        "top left",
        "bottom right",
        "bottom left",
        "middle right",
        "middle left",
        "top center",
        "bottom center",
    ]

    for loc in ordered:
        nid = loc["id"]
        cat = loc.get("category", "other").lower()
        icon = category_icons.get(cat, "📍")
        raw_x = float(loc.get("x", 0.0) or 0.0)
        raw_y = float(loc.get("y", 0.0) or 0.0)
        pref = _compute_text_position(raw_x, raw_y, floor_filter)
        pos_map[nid] = pref

        # Origin/Destination already render dedicated clear pin badges
        if nid in endpoint_set:
            label_map[nid] = ""
            continue

        is_key = (
            cat in ("gate", "library", "ramp")
            or (cat == "elevator" and (floor_filter is not None or loc.get("floor") == 0))
            or nid == selected_location_id
        )
        if not (effective_show_all or is_key):
            label_map[nid] = ""
            continue

        # In All-Floors Overview (multi-building plate), avoid repeating elevator shaft labels on every stacked floor
        if floor_filter is None and is_jain_map and cat == "elevator" and loc.get("floor", 0) != 0 and nid != selected_location_id:
            label_map[nid] = ""
            continue

        candidate_text = f"{icon} {_format_short_map_label(loc)}"
        cx, cy = coords[nid]
        trial_order = [pref] + [a for a in anchors if a != pref]
        placed_pos = None
        for cand_pos in trial_order:
            box = _anchor_box(cx, cy, candidate_text, cand_pos, span_x, span_y)
            if not any(_boxes_overlap(box, existing) for existing in placed_boxes):
                placed_boxes.append(box)
                placed_pos = cand_pos
                break

        if placed_pos is not None:
            label_map[nid] = candidate_text
            pos_map[nid] = placed_pos
        else:
            label_map[nid] = ""

    return label_map, pos_map


def _build_route_polyline_coords(
    sub_path: List[str],
    coords: Dict[str, Tuple[float, float]],
    visible_nodes: Set[str],
    floor_filter: Optional[int],
    campus_map: CampusMap,
) -> Tuple[List[Optional[float]], List[Optional[float]], List[float], List[float], List[str]]:
    """Build Plotly line segments and floor-transition markers for a route node slice."""
    route_xs: List[Optional[float]] = []
    route_ys: List[Optional[float]] = []
    transition_xs: List[float] = []
    transition_ys: List[float] = []
    transition_texts: List[str] = []

    for i in range(len(sub_path) - 1):
        u, v = sub_path[i], sub_path[i + 1]
        u_vis = u in coords and (floor_filter is None or u in visible_nodes)
        v_vis = v in coords and (floor_filter is None or v in visible_nodes)
        if u_vis and v_vis:
            ux, uy = coords[u]
            vx, vy = coords[v]
            if route_xs and route_xs[-1] != ux:
                route_xs.append(None)
                route_ys.append(None)
            if not route_xs or route_xs[-1] is None:
                route_xs.extend([ux, vx])
                route_ys.extend([uy, vy])
            else:
                route_xs.append(vx)
                route_ys.append(vy)
        elif floor_filter is not None and (u_vis ^ v_vis):
            vis_id = u if u_vis else v
            other_id = v if u_vis else u
            tx, ty = coords[vis_id]
            other_fl = (campus_map.get_location(other_id) or {}).get("floor", 0)
            fl_lbl = "Outdoor" if other_fl == -1 else f"Floor {other_fl}"
            direction = "to" if u_vis else "from"
            transition_xs.append(tx)
            transition_ys.append(ty)
            transition_texts.append(f"Route continues {direction} {fl_lbl} ({other_id})")

    return route_xs, route_ys, transition_xs, transition_ys, transition_texts


def _resolve_floor_display_offset(
    target_floor: int,
    coords: Dict[str, Tuple[float, float]],
    campus_map: CampusMap,
    hint_node_id: Optional[str] = None,
) -> Tuple[float, float]:
    """Compute (dx, dy) plate translation for coordinates on `target_floor`."""
    if hint_node_id and hint_node_id in coords:
        loc = campus_map.get_location(hint_node_id)
        if loc is not None:
            return coords[hint_node_id][0] - float(loc.get("x", 0.0)), coords[hint_node_id][1] - float(loc.get("y", 0.0))
    for loc in campus_map.get_all_locations():
        nid = loc["id"]
        if loc.get("floor") == target_floor and nid in coords:
            return coords[nid][0] - float(loc.get("x", 0.0)), coords[nid][1] - float(loc.get("y", 0.0))
    return 0.0, 0.0


def create_indoor_map_figure(
    campus_map: CampusMap,
    floor_filter: Optional[int] = None,
    highlight_route: Optional[List[str]] = None,
    selected_location_id: Optional[str] = None,
    show_all_labels: Optional[bool] = None,
    accessibility_mode: str = "all",
    visible_layers: Optional[List[str]] = None,
    highlighted_building_id: Optional[str] = None,
    live_nav_state: Optional[Dict[str, Any]] = None,
) -> go.Figure:
    """Construct an interactive Plotly figure representing the schematic indoor campus map.

    Color Coding:
    - Green (#2d6a4f): Accessible open pathways and ramps.
    - Teal (#2a9d8f): Elevator vertical connections.
    - Orange (#e76f51): Staircase connections.
    - Red (#e63946): Verified blocked pathways (dynamically synchronized).
    - Grey (#6c757d): Unknown or unverified accessibility.
    - Glowing Gold/Amber (#f59e0b): Active highlighted navigation route.

    Args:
        campus_map: CampusMap instance with live graph.
        floor_filter: None for All Floors (side-by-side), or 0 / 1 for isolated floor.
        highlight_route: Optional list of location IDs along calculated route.
        selected_location_id: Optional location ID to highlight on map.
        live_nav_state: Optional Phase 19 live positioning/navigation overlay dict.

    Returns:
        Configured Plotly Figure.
    """
    graph = campus_map.graph
    coords = calculate_display_coordinates(campus_map, floor_filter)

    # Resolve active map layers cleanly for outdoor & campus-wide views
    is_jain_map_early = len(campus_map.locations) > 20
    active_layer_set: Optional[Set[str]] = None
    if visible_layers is not None:
        norm = {str(x).strip().lower() for x in visible_layers if str(x).strip()}
        if "all_campus" not in norm:
            active_layer_set = norm

    # Determine node IDs to include in visual
    if floor_filter is not None:
        visible_nodes = {
            loc["id"]
            for loc in campus_map.get_all_locations()
            if loc.get("floor") == floor_filter
        }
    else:
        visible_nodes = set(campus_map.locations.keys())

    if active_layer_set is not None and is_jain_map_early:
        from modules.campus_expansion import filter_locations_by_layers

        layer_matched = filter_locations_by_layers(campus_map, list(active_layer_set))
        keep_priority = set(highlight_route or [])
        if selected_location_id:
            keep_priority.add(selected_location_id)
        if live_nav_state and live_nav_state.get("next_waypoint_id"):
            keep_priority.add(str(live_nav_state["next_waypoint_id"]))
        visible_nodes = {nid for nid in visible_nodes if nid in layer_matched or nid in keep_priority}

    show_pedestrian_edges = active_layer_set is None or "pedestrian_pathways" in active_layer_set or (floor_filter is not None and floor_filter >= 0)
    show_roads_layer = active_layer_set is None or "roads" in active_layer_set
    show_gardens_layer = active_layer_set is None or "gardens_open_spaces" in active_layer_set

    fig = go.Figure()

    # Route edge set for fast lookup
    route_edges: Set[Tuple[str, str]] = set()
    if highlight_route and len(highlight_route) > 1:
        for i in range(len(highlight_route) - 1):
            u, v = highlight_route[i], highlight_route[i + 1]
            route_edges.add((u, v))
            route_edges.add((v, u))

    # --- 0. RENDER EXPANDED 2D CAMPUS BUILDINGS, ROADS, WATER & PARKLAND ---
    if is_jain_map_early and floor_filter in (-1, None):
        from modules.campus_expansion import load_campus_expansion_bundle

        bundle = (campus_map._raw_data or {}).get("expansion")
        if bundle:
            blds = (campus_map._raw_data or {}).get("buildings", [])
            roads_data = bundle.get("roads", [])
            water_features = bundle.get("water_features", [])
            zones_data = bundle.get("zones", [])
        else:
            exp_bundle = load_campus_expansion_bundle()
            blds = exp_bundle["buildings"].get("buildings", [])
            roads_data = exp_bundle["pathways"].get("roads", [])
            water_features = exp_bundle["landmarks"].get("water_features", [])
            zones_data = exp_bundle["boundaries"].get("zones", [])

        # Water bodies (Pond & Swimming Pool basin)
        if show_gardens_layer or (active_layer_set is None or "sports_recreation" in active_layer_set):
            for wf in water_features:
                poly = wf.get("polygon", [])
                if not poly:
                    continue
                is_pool = "POOL" in str(wf.get("id", "")).upper()
                if is_pool and active_layer_set is not None and "sports_recreation" not in active_layer_set:
                    continue
                if not is_pool and not show_gardens_layer:
                    continue
                wxs = [p[0] for p in poly]
                wys = [p[1] for p in poly]
                fig.add_trace(
                    go.Scatter(
                        x=wxs,
                        y=wys,
                        mode="lines",
                        fill="toself",
                        fillcolor="rgba(14, 165, 233, 0.36)" if is_pool else "rgba(56, 189, 248, 0.28)",
                        line=dict(color="#38BDF8", width=1.8),
                        name=wf.get("name", "Water Feature"),
                        hoverinfo="text",
                        hovertext=f"<b>🌊 {wf.get('name', 'Water Feature')}</b>",
                        showlegend=False,
                    )
                )

        # Campus roadways & highways (main arterials vs secondary campus loops)
        if show_roads_layer:
            for idx_r, rd in enumerate(roads_data):
                pts = rd.get("points", [])
                if len(pts) < 2:
                    continue
                rxs = [p[0] for p in pts]
                rys = [p[1] for p in pts]
                rtype = rd.get("road_type", "campus_road")
                is_main_road = rtype in ("highway", "arterial", "campus_avenue")
                rw = 13 if rtype == "highway" else (9 if rtype in ("arterial", "campus_avenue") else 7)
                road_fill = "rgba(51, 65, 85, 0.62)" if is_main_road else "rgba(100, 116, 139, 0.36)"
                line_dash_color = "rgba(226, 232, 240, 0.68)" if is_main_road else "rgba(203, 213, 225, 0.42)"
                if is_main_road:
                    fig.add_trace(
                        go.Scatter(
                            x=rxs,
                            y=rys,
                            mode="lines",
                            line=dict(color="rgba(148, 163, 184, 0.28)", width=rw + 4),
                            hoverinfo="skip",
                            showlegend=False,
                            legendgroup="campus_roads",
                        )
                    )
                fig.add_trace(
                    go.Scatter(
                        x=rxs,
                        y=rys,
                        mode="lines",
                        line=dict(color=road_fill, width=rw),
                        name="Campus Roadways" if idx_r == 0 else None,
                        hoverinfo="text",
                        hovertext=f"<b>🛣️ {rd.get('name', 'Campus Road')}</b><br>Width: ~{rd.get('width_m', 5)}m · {rd.get('verification_status', 'IMAGE_DERIVED')}",
                        showlegend=(idx_r == 0),
                        legendgroup="campus_roads",
                    )
                )
                fig.add_trace(
                    go.Scatter(
                        x=rxs,
                        y=rys,
                        mode="lines",
                        line=dict(color=line_dash_color, width=1.5 if is_main_road else 1.1, dash="dash"),
                        hoverinfo="skip",
                        showlegend=False,
                        legendgroup="campus_roads",
                    )
                )

        # Landscaped garden & parkland canopy clusters (2D sync with 3D trees, strictly off pathways & roads)
        if show_gardens_layer and (locals().get("zones_data")):
            import math as _math
            _out_nodes_2d = [
                (nd.get("coordinates") or (nd.get("x", 0.0), nd.get("y", 0.0)))
                for _, nd in campus_map.graph.nodes(data=True)
                if nd.get("floor") == -1
            ]
            _out_edges_2d = [
                (
                    campus_map.graph.nodes[u].get("coordinates") or (campus_map.graph.nodes[u].get("x", 0.0), campus_map.graph.nodes[u].get("y", 0.0)),
                    campus_map.graph.nodes[v].get("coordinates") or (campus_map.graph.nodes[v].get("x", 0.0), campus_map.graph.nodes[v].get("y", 0.0)),
                )
                for u, v in campus_map.graph.edges()
                if campus_map.graph.nodes[u].get("floor") == -1 and campus_map.graph.nodes[v].get("floor") == -1
            ]

            def _seg_dist_2d(px: float, py: float, p1: Any, p2: Any) -> float:
                dx = float(p2[0]) - float(p1[0])
                dy = float(p2[1]) - float(p1[1])
                l2 = dx * dx + dy * dy
                t = max(0.0, min(1.0, ((px - float(p1[0])) * dx + (py - float(p1[1])) * dy) / l2)) if l2 > 1e-6 else 0.0
                return _math.hypot(px - (float(p1[0]) + t * dx), py - (float(p1[1]) + t * dy))

            def _in_poly_2d(px: float, py: float, poly: List[List[float]]) -> bool:
                inside = False
                n = len(poly)
                for i in range(n):
                    j = (i - 1) % n
                    xi, yi = float(poly[i][0]), float(poly[i][1])
                    xj, yj = float(poly[j][0]), float(poly[j][1])
                    if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / ((yj - yi) or 1e-9) + xi):
                        inside = not inside
                return inside

            _canopy_x: List[float] = []
            _canopy_y: List[float] = []
            for _zn in (locals().get("zones_data") or []):
                if str(_zn.get("layer", "")).lower() != "gardens_open_spaces":
                    continue
                _zpoly = _zn.get("polygon", [])
                if len(_zpoly) < 3:
                    continue
                _zxs = [float(p[0]) for p in _zpoly]
                _zys = [float(p[1]) for p in _zpoly]
                _gx = min(_zxs) + 5.0
                while _gx <= max(_zxs) - 4.0:
                    _gy = min(_zys) + 5.0
                    while _gy <= max(_zys) - 4.0:
                        if _in_poly_2d(_gx, _gy, _zpoly):
                            _clear = not any(_math.hypot(_gx - nx, _gy - ny) < 8.5 for nx, ny in _out_nodes_2d)
                            if _clear:
                                _clear = not any(_seg_dist_2d(_gx, _gy, e1, e2) < 8.5 for e1, e2 in _out_edges_2d)
                            if _clear:
                                for _rd in (locals().get("roads_data") or []):
                                    _rpts = _rd.get("points", [])
                                    _rhw = float(_rd.get("width_m", 5.0)) * 0.6 + 6.5
                                    for _ri in range(len(_rpts) - 1):
                                        if _seg_dist_2d(_gx, _gy, _rpts[_ri], _rpts[_ri + 1]) < _rhw:
                                            _clear = False
                                            break
                                    if not _clear:
                                        break
                            if _clear:
                                for _wf in (locals().get("water_features") or []):
                                    _wp = _wf.get("polygon", [])
                                    if _wp and _in_poly_2d(_gx, _gy, _wp):
                                        _clear = False
                                        break
                            if _clear:
                                _canopy_x.append(round(_gx, 1))
                                _canopy_y.append(round(_gy, 1))
                        _gy += 14.0
                    _gx += 14.0
            if _canopy_x:
                fig.add_trace(
                    go.Scatter(
                        x=_canopy_x,
                        y=_canopy_y,
                        mode="markers",
                        marker=dict(
                            size=11,
                            color="rgba(34, 197, 94, 0.24)",
                            line=dict(color="rgba(22, 163, 74, 0.48)", width=1.1),
                        ),
                        name="Parkland Tree Canopies",
                        hoverinfo="skip",
                        showlegend=True,
                        legendgroup="campus_gardens",
                    )
                )

        # Building footprints & interactive hover polygons (coordinated with 3D facade palette)
        _bld_layer_colors = {
            "academic_buildings": ("rgba(125, 211, 252, 0.20)", "#7DD3FC"),
            "hostels": ("rgba(217, 160, 102, 0.22)", "#D9A066"),
            "food_dining": ("rgba(134, 239, 172, 0.20)", "#86EFAC"),
            "sports_recreation": ("rgba(96, 165, 250, 0.18)", "#60A5FA"),
            "accessibility_infrastructure": ("rgba(148, 163, 184, 0.22)", "#CBD5E1"),
        }
        for bld in blds:
            blayer = str(bld.get("layer", "academic_buildings")).lower()
            if active_layer_set is not None and blayer not in active_layer_set and bld["id"] != highlighted_building_id:
                continue
            fcolor, lcolor = _bld_layer_colors.get(blayer, ("rgba(53, 217, 154, 0.16)", "#35D99A"))
            is_hi = highlighted_building_id == bld["id"]
            sub_wings = bld.get("sub_wings")
            polys = [w.get("polygon", []) for w in sub_wings] if sub_wings else [bld.get("footprint_polygon", [])]
            nav_badge = "Yes (Floors 0-4)" if bld.get("indoor_navigation_supported") else "Exterior Approach Only"
            b_hover = (
                f"<b>🏛️ {bld.get('name')}</b><br>"
                f"Tier {bld.get('tier', 2)} · Floors: {bld.get('floors', 1)} · {bld.get('category', '').capitalize()}<br>"
                f"Indoor Navigation: <b>{nav_badge}</b><br>"
                f"Confidence: {bld.get('confidence_level', 'Moderate')} ({bld.get('verification_status', 'IMAGE_DERIVED')})"
            )
            for p_poly in polys:
                if not p_poly:
                    continue
                fig.add_trace(
                    go.Scatter(
                        x=[p[0] for p in p_poly],
                        y=[p[1] for p in p_poly],
                        mode="lines",
                        fill="toself",
                        fillcolor="rgba(250, 204, 21, 0.28)" if is_hi else fcolor,
                        line=dict(color="#FACC15" if is_hi else lcolor, width=3.2 if is_hi else 1.8),
                        hoverinfo="text",
                        hovertext=b_hover,
                        showlegend=False,
                    )
                )

    # --- 1. RENDER BASE CONNECTIVITY EDGES ---
    for u, v, data in graph.edges(data=True):
        if u not in visible_nodes or v not in visible_nodes:
            continue
        if u not in coords or v not in coords:
            continue
        is_route_edge = bool(highlight_route and (u, v) in route_edges)
        if not show_pedestrian_edges and not is_route_edge:
            continue

        x0, y0 = coords[u]
        x1, y1 = coords[v]

        status = str(data.get("status", "open")).lower()
        is_acc = data.get("wheelchair_accessible")
        has_stairs = bool(data.get("has_stairs", False))
        has_elevator = bool(data.get("has_elevator", False))
        has_ramp = bool(data.get("has_ramp", False))

        # Determine line styling and color based on accessibility
        if status in ("blocked", "closed", "maintenance", "under_maintenance"):
            line_color = "#F87171"  # Error Red
            line_dash = "dash"
            line_width = 3.5
            edge_desc = "⛔ Blocked Pathway"
        elif has_elevator:
            line_color = "#60A5FA"  # Info Blue/Teal
            line_dash = "solid"
            line_width = 4.0
            edge_desc = "🛗 Elevator Connection"
        elif has_stairs and is_acc is not True:
            line_color = "#F5B942"  # Warning Amber/Orange
            line_dash = "dot"
            line_width = 3.0
            edge_desc = "🪜 Staircase (Inaccessible)"
        elif has_ramp:
            line_color = "#35D99A"  # Accent Green
            line_dash = "solid"
            line_width = 3.5
            edge_desc = "♿ Accessible Ramp"
        elif is_acc is True:
            line_color = "#16A36A"  # Primary Green
            line_dash = "solid"
            line_width = 3.0
            edge_desc = "🟢 Accessible Corridor"
        elif is_acc is False:
            line_color = "#F87171"
            line_dash = "dot"
            line_width = 2.8
            edge_desc = "🔴 Inaccessible Pathway"
        else:
            line_color = "#9CAFA5"  # Secondary Text Grey
            line_dash = "dashdot"
            line_width = 2.5
            edge_desc = "⚪ Unknown Accessibility"

        # Dim base edge if a route is actively highlighted or accessibility filter active
        is_route_edge = highlight_route and (u, v) in route_edges
        if accessibility_mode == "wheelchair_only" and (is_acc is not True or has_stairs or status in ("blocked", "closed", "maintenance", "under_maintenance")):
            line_opacity = 0.14
        elif accessibility_mode == "barriers_highlight" and not (has_stairs or status in ("blocked", "closed", "maintenance", "under_maintenance") or has_elevator or has_ramp):
            line_opacity = 0.22
        elif highlight_route and not is_route_edge:
            line_opacity = 0.30
        else:
            line_opacity = 0.95

        u_name = campus_map.get_location(u)["name"]
        v_name = campus_map.get_location(v)["name"]
        hover_text = (
            f"<b>{edge_desc}</b><br>[{u}] {u_name} ↔ [{v}] {v_name}<br>"
            f"Traversable Distance: {data.get('distance', 0)} m<br>"
            f"Status: {status.capitalize()}"
        )

        fig.add_trace(
            go.Scatter(
                x=[x0, x1],
                y=[y0, y1],
                mode="lines",
                line=dict(color=line_color, width=line_width, dash=line_dash),
                opacity=line_opacity,
                hoverinfo="text",
                hovertext=hover_text,
                showlegend=False,
            )
        )

    # --- 2. RENDER HIGHLIGHTED ROUTE TRACE OVERLAY (WITH COMPLETED/REMAINING SPLIT) ---
    if highlight_route and len(highlight_route) > 1:
        completed_idx = 0
        if live_nav_state and live_nav_state.get("completed_idx") is not None:
            completed_idx = max(0, min(len(highlight_route) - 1, int(live_nav_state["completed_idx"])))

        route_slices = []
        if 0 < completed_idx < len(highlight_route) - 1:
            route_slices.append((highlight_route[: completed_idx + 1], "#10B981", 7.5, "Completed Route"))
            route_slices.append((highlight_route[completed_idx:], "#F59E0B", 7.0, "Remaining Route"))
        elif completed_idx >= len(highlight_route) - 1 and len(highlight_route) > 1 and live_nav_state and live_nav_state.get("active"):
            route_slices.append((highlight_route, "#10B981", 7.5, "Completed Route"))
        else:
            route_slices.append((highlight_route, "#f59e0b", 7.0, "Active Navigation Route"))

        all_txs: List[float] = []
        all_tys: List[float] = []
        all_ttexts: List[str] = []
        for sub_path, seg_color, seg_width, trace_name in route_slices:
            if len(sub_path) < 2:
                continue
            r_xs, r_ys, t_xs, t_ys, t_texts = _build_route_polyline_coords(
                sub_path, coords, visible_nodes, floor_filter, campus_map
            )
            all_txs.extend(t_xs)
            all_tys.extend(t_ys)
            all_ttexts.extend(t_texts)
            if len(r_xs) > 1:
                fig.add_trace(
                    go.Scatter(
                        x=r_xs,
                        y=r_ys,
                        mode="lines",
                        line=dict(color=seg_color, width=seg_width),
                        opacity=0.95,
                        name=trace_name,
                        hoverinfo="skip",
                    )
                )

        if all_txs:
            fig.add_trace(
                go.Scatter(
                    x=all_txs,
                    y=all_tys,
                    mode="markers",
                    marker=dict(size=22, color="rgba(245, 158, 11, 0.28)", symbol="diamond", line=dict(width=2.5, color="#F59E0B")),
                    name="Floor Transition Point",
                    hoverinfo="text",
                    hovertext=all_ttexts,
                )
            )

    # --- 3. RENDER CAMPUS LOCATION NODES ---
    category_colors = {
        "entrance": "#10B981",
        "gate": "#059669",
        "lobby": "#16A36A",
        "elevator": "#38BDF8",
        "stairs": "#F59E0B",
        "restroom": "#818CF8",
        "classroom": "#60A5FA",
        "auditorium": "#A855F7",
        "cafeteria": "#FB923C",
        "lab": "#35D99A",
        "library": "#0EA5E9",
        "office": "#64748B",
        "sports": "#EAB308",
        "admin": "#14B8A6",
        "ramp": "#34D399",
        "parking": "#6366F1",
        "residential": "#F59E0B",
        "garden": "#22C55E",
    }

    category_icons = {
        "entrance": "🚪",
        "gate": "⛩️",
        "lobby": "🏛️",
        "elevator": "🛗",
        "stairs": "🪜",
        "restroom": "🚻",
        "classroom": "🏫",
        "auditorium": "🎭",
        "cafeteria": "🥪",
        "lab": "🔬",
        "library": "📚",
        "office": "💼",
        "sports": "⚽",
        "admin": "🏛️",
        "ramp": "♿",
        "parking": "🅿️",
        "residential": "🏠",
        "garden": "🌳",
    }

    # Group locations by category for clean Plotly legend
    categorized_nodes: Dict[str, List[Dict[str, Any]]] = {}
    for loc in campus_map.get_all_locations():
        if loc["id"] in visible_nodes and loc["id"] in coords:
            cat = loc.get("category", "other").lower()
            categorized_nodes.setdefault(cat, []).append(loc)

    is_jain_map = len(campus_map.locations) > 20
    # Default label policy: concise readable labels on single floors; clean landmark-only labels on multi-plate overview
    effective_show_all = show_all_labels if show_all_labels is not None else (floor_filter is not None or not is_jain_map)
    visible_loc_list = [
        loc for loc in campus_map.get_all_locations()
        if loc["id"] in visible_nodes and loc["id"] in coords
    ]
    resolved_labels, resolved_positions = _resolve_non_overlapping_labels(
        nodes=visible_loc_list,
        coords=coords,
        category_icons=category_icons,
        floor_filter=floor_filter,
        effective_show_all=effective_show_all,
        highlight_route=highlight_route,
        selected_location_id=selected_location_id,
        is_jain_map=is_jain_map,
    )

    for cat, loc_list in categorized_nodes.items():
        cat_xs = [coords[loc["id"]][0] for loc in loc_list]
        cat_ys = [coords[loc["id"]][1] for loc in loc_list]
        cat_color = category_colors.get(cat, "#4a5568")

        hover_texts = []
        display_labels = []
        text_positions = []
        for loc in loc_list:
            fl_val = loc.get("floor", 0)
            fl_text = "Outdoor Grounds" if fl_val == -1 else f"Floor {fl_val}"
            wa_flag = loc.get("wheelchair_accessible")
            if wa_flag is True:
                acc_str = "✅ Step-Free Accessible"
            elif wa_flag is False:
                acc_str = "⚠️ Stair Access / Restriction"
            else:
                acc_str = "⚪ Unknown Accessibility"
            verif = loc.get("verification_status", "IMAGE_DERIVED")
            ht = (
                f"<b>[{loc['id']}] {loc['name']}</b><br>"
                f"Building: {loc.get('building', 'Academic Complex')}<br>"
                f"Level: {fl_text} · Category: {cat.capitalize()}<br>"
                f"Accessibility: {acc_str} · Data: {verif}<br>"
                f"Coordinates: ({loc.get('x')}, {loc.get('y')})"
            )
            hover_texts.append(ht)

            nid = loc["id"]
            display_labels.append(resolved_labels.get(nid, ""))
            text_positions.append(resolved_positions.get(nid, "top center"))

        fig.add_trace(
            go.Scatter(
                x=cat_xs,
                y=cat_ys,
                mode="markers+text",
                marker=dict(
                    size=15 if floor_filter is not None else 12,
                    color=cat_color,
                    line=dict(width=2, color="#07130F"),
                ),
                text=display_labels,
                textposition=text_positions,
                textfont=dict(size=9.5 if floor_filter is not None else 8.5, color="#F8FAFC", family="Arial, sans-serif"),
                name=cat.capitalize(),
                hoverinfo="text",
                hovertext=hover_texts,
            )
        )

    # --- 4. RENDER SPECIAL START / DESTINATION / SELECTION MARKERS ---
    if highlight_route:
        # Start marker (Green pin halo)
        start_id = highlight_route[0]
        if start_id in coords and start_id in visible_nodes:
            sx, sy = coords[start_id]
            fig.add_trace(
                go.Scatter(
                    x=[sx],
                    y=[sy],
                    mode="markers+text",
                    marker=dict(
                        size=24,
                        color="#16A36A",
                        symbol="circle",
                        line=dict(width=3, color="#35D99A"),
                    ),
                    text=["🟢 Origin"],
                    textposition="bottom center",
                    textfont=dict(size=11, color="#35D99A"),
                    name="Route Origin",
                    hoverinfo="text",
                    hovertext=f"<b>Route Starting Point:</b> {campus_map.get_location(start_id)['name']}",
                )
            )

        # Destination marker (Checkered/Red flag halo)
        dest_id = highlight_route[-1]
        if dest_id in coords and dest_id in visible_nodes:
            dx, dy = coords[dest_id]
            fig.add_trace(
                go.Scatter(
                    x=[dx],
                    y=[dy],
                    mode="markers+text",
                    marker=dict(
                        size=24,
                        color="#F87171",
                        symbol="star",
                        line=dict(width=3, color="#FFFFFF"),
                    ),
                    text=["🏁 Destination"],
                    textposition="bottom center",
                    textfont=dict(size=11, color="#F87171"),
                    name="Route Destination",
                    hoverinfo="text",
                    hovertext=f"<b>Route Destination:</b> {campus_map.get_location(dest_id)['name']}",
                )
            )

    # Selected location marker (Halo circle)
    if selected_location_id and selected_location_id in coords:
        if floor_filter is None or selected_location_id in visible_nodes:
            px, py = coords[selected_location_id]
            sel_loc = campus_map.get_location(selected_location_id)
            sel_name = sel_loc["name"] if sel_loc else selected_location_id
            fig.add_trace(
                go.Scatter(
                    x=[px],
                    y=[py],
                    mode="markers",
                    marker=dict(
                        size=28,
                        color="rgba(53, 217, 154, 0.25)",
                        symbol="circle",
                        line=dict(width=3, color="#35D99A"),
                    ),
                    name="Selected Location",
                    hoverinfo="text",
                    hovertext=f"<b>Selected Inspector Target:</b> {sel_name}",
                )
            )

    # --- 4B. RENDER PHASE 19 LIVE POSITION MARKER, ACCURACY CIRCLE & NEXT WAYPOINT ---
    if live_nav_state:
        next_wp_id = live_nav_state.get("next_waypoint_id")
        if next_wp_id and next_wp_id in coords and (floor_filter is None or next_wp_id in visible_nodes):
            nx, ny = coords[next_wp_id]
            next_loc = campus_map.get_location(next_wp_id)
            next_name = next_loc["name"] if next_loc else next_wp_id
            fig.add_trace(
                go.Scatter(
                    x=[nx],
                    y=[ny],
                    mode="markers",
                    marker=dict(
                        size=24,
                        color="rgba(56, 189, 248, 0.22)",
                        symbol="diamond",
                        line=dict(width=2.5, color="#38BDF8"),
                    ),
                    name="Next Waypoint",
                    hoverinfo="text",
                    hovertext=f"<b>Next Waypoint:</b> {next_name} ({next_wp_id})",
                )
            )

        fix_data = live_nav_state.get("fix")
        if isinstance(fix_data, dict):
            raw_x = fix_data.get("campus_x", fix_data.get("x"))
            raw_y = fix_data.get("campus_z", fix_data.get("y"))
            if raw_x is not None and raw_y is not None:
                fix_floor = int(fix_data.get("floor", -1))
                if floor_filter is None or floor_filter == fix_floor:
                    nearest_id = fix_data.get("matched_location_id") or fix_data.get("nearest_node_id")
                    dx, dy = _resolve_floor_display_offset(
                        fix_floor, coords, campus_map, nearest_id
                    )
                    ux = float(raw_x) + dx
                    uy = float(raw_y) + dy
                    acc_m = fix_data.get("accuracy_m")
                    simulated = bool(fix_data.get("is_simulated", fix_data.get("simulated", False)))
                    src_type = str(fix_data.get("source_type", "NONE")).upper()
                    badge = str(fix_data.get("status_badge") or fix_data.get("status") or "LIVE POSITION")

                    if acc_m is not None:
                        try:
                            acc_val = float(acc_m)
                        except (TypeError, ValueError):
                            acc_val = 0.0
                        if acc_val > 0.0:
                            draw_r = max(2.5, min(95.0, acc_val))
                            angles = [2.0 * math.pi * k / 36.0 for k in range(37)]
                            cxs = [ux + draw_r * math.cos(a) for a in angles]
                            cys = [uy + draw_r * math.sin(a) for a in angles]
                            fig.add_trace(
                                go.Scatter(
                                    x=cxs,
                                    y=cys,
                                    mode="lines",
                                    fill="toself",
                                    fillcolor="rgba(56, 189, 248, 0.14)" if not simulated else "rgba(192, 132, 252, 0.14)",
                                    line=dict(color="#38BDF8" if not simulated else "#C084FC", width=1.6, dash="dot"),
                                    name=f"Accuracy (±{acc_val:.0f} m)",
                                    hoverinfo="text",
                                    hovertext=f"<b>Position Accuracy</b><br>±{acc_val:.1f} m reported ({badge})",
                                )
                            )

                    marker_color = "#C084FC" if simulated else ("#38BDF8" if src_type in ("GPS", "QR", "QR_CHECKPOINT") else "#F59E0B")
                    label_txt = "🧪 SIM TEST POS" if simulated else f"📍 {src_type or 'POS'}"
                    fig.add_trace(
                        go.Scatter(
                            x=[ux],
                            y=[uy],
                            mode="markers+text",
                            text=[label_txt],
                            textposition="top center",
                            textfont=dict(size=10, color="#F8FAFC"),
                            marker=dict(
                                size=17,
                                color=marker_color,
                                symbol="circle",
                                line=dict(width=3, color="#FFFFFF"),
                            ),
                            name="Live User Position",
                            hoverinfo="text",
                            hovertext=(
                                f"<b>{badge}</b><br>"
                                f"Nearest Node: {nearest_id or 'Uncertain'}<br>"
                                f"Confidence: {fix_data.get('confidence', 'UNKNOWN')}"
                            ),
                        )
                    )

    # --- 5. RENDER ARCHITECTURAL FLOOR BOUNDARIES & ZONES ---
    annotations = []
    shapes = []
    is_jain = len(campus_map.locations) > 20

    if is_jain:
        if floor_filter in (0, 1, 2, 3, 4):
            # FET 5-Floor Architectural Floor Plan
            floor_names = {
                0: "Ground Floor (Level 0) - Foundation Labs & Foyer",
                1: "First Floor (Level 1) - Computing & Electronics",
                2: "Second Floor (Level 2) - Software & Department Classrooms",
                3: "Third Floor (Level 3) - Core Sciences & Design Studios",
                4: "Fourth Floor (Level 4) - Executive Dean & High-Performance Computing",
            }
            # Central Atrium & Rotunda circle
            shapes.append(
                dict(
                    type="circle",
                    x0=-15,
                    y0=-15,
                    x1=15,
                    y1=15,
                    line=dict(color="rgba(53, 217, 154, 0.45)", width=2),
                    fillcolor="rgba(18, 40, 32, 0.6)",
                    layer="below",
                )
            )
            # South Entrance & Elevator Foyer
            shapes.append(
                dict(
                    type="rect",
                    x0=-18,
                    y0=12,
                    x1=18,
                    y1=28,
                    line=dict(color="rgba(53, 217, 154, 0.35)", width=1.5),
                    fillcolor="rgba(22, 163, 106, 0.12)",
                    layer="below",
                )
            )
            # West Academic Wing
            shapes.append(
                dict(
                    type="rect",
                    x0=-38,
                    y0=-18,
                    x1=-16,
                    y1=18,
                    line=dict(color="rgba(96, 165, 250, 0.35)", width=1.5),
                    fillcolor="rgba(13, 31, 24, 0.5)",
                    layer="below",
                )
            )
            # East Academic Wing
            shapes.append(
                dict(
                    type="rect",
                    x0=16,
                    y0=-18,
                    x1=38,
                    y1=18,
                    line=dict(color="rgba(96, 165, 250, 0.35)", width=1.5),
                    fillcolor="rgba(13, 31, 24, 0.5)",
                    layer="below",
                )
            )
            # North Wing
            shapes.append(
                dict(
                    type="rect",
                    x0=-16,
                    y0=-34,
                    x1=16,
                    y1=-16,
                    line=dict(color="rgba(96, 165, 250, 0.35)", width=1.5),
                    fillcolor="rgba(13, 31, 24, 0.5)",
                    layer="below",
                )
            )

            annotations.append(
                dict(
                    x=0,
                    y=36.5,
                    text=f"<b>🏛️ FET Complex: {floor_names.get(floor_filter, '')}</b>",
                    font=dict(size=13, color="#35D99A"),
                    showarrow=False,
                )
            )
            annotations.append(
                dict(
                    x=0,
                    y=-4,
                    text="<b>Central Atrium & Rotunda</b>",
                    font=dict(size=10, color="rgba(167, 243, 208, 0.55)"),
                    showarrow=False,
                )
            )
            annotations.append(
                dict(
                    x=-27,
                    y=19.5,
                    text="<b>West Wing</b>",
                    font=dict(size=10, color="rgba(156, 175, 165, 0.75)"),
                    showarrow=False,
                )
            )
            annotations.append(
                dict(
                    x=27,
                    y=19.5,
                    text="<b>East Wing</b>",
                    font=dict(size=10, color="rgba(156, 175, 165, 0.75)"),
                    showarrow=False,
                )
            )
            annotations.append(
                dict(
                    x=0,
                    y=-36.5,
                    text="<b>North Wing & Seminar</b>",
                    font=dict(size=10, color="rgba(156, 175, 165, 0.75)"),
                    showarrow=False,
                )
            )
            annotations.append(
                dict(
                    x=0,
                    y=30.5,
                    text="<b>South Entrance & Elevators</b>",
                    font=dict(size=10, color="rgba(156, 175, 165, 0.75)"),
                    showarrow=False,
                )
            )

            x_range = [-50, 50]
            y_range = [-42, 41]

        elif floor_filter == -1:
            # JAIN Complete Outdoor Campus Grounds (North UP: negative Y top, positive Y bottom)
            from modules.campus_expansion import load_campus_expansion_bundle

            bundle = (campus_map._raw_data or {}).get("expansion") or {
                "campus_outer_boundary": load_campus_expansion_bundle()["boundaries"].get("campus_outer_boundary", []),
                "zones": load_campus_expansion_bundle()["boundaries"].get("zones", []),
            }
            outer_b = bundle.get("campus_outer_boundary", [])
            if len(outer_b) >= 4:
                shapes.append(
                    dict(
                        type="rect",
                        x0=min(p[0] for p in outer_b),
                        y0=min(p[1] for p in outer_b),
                        x1=max(p[0] for p in outer_b),
                        y1=max(p[1] for p in outer_b),
                        line=dict(color="rgba(53, 217, 154, 0.25)", width=1.5, dash="dash"),
                        fillcolor="rgba(7, 19, 15, 0.35)",
                        layer="below",
                    )
                )

            for zn in bundle.get("zones", []):
                zlayer = str(zn.get("layer", "gardens_open_spaces")).lower()
                if active_layer_set is not None and zlayer not in active_layer_set:
                    continue
                zpoly = zn.get("polygon", [])
                if len(zpoly) >= 4:
                    shapes.append(
                        dict(
                            type="rect",
                            x0=min(p[0] for p in zpoly),
                            y0=min(p[1] for p in zpoly),
                            x1=max(p[0] for p in zpoly),
                            y1=max(p[1] for p in zpoly),
                            line=dict(color=zn.get("line_color", "rgba(53, 217, 154, 0.35)"), width=1.4, dash="dot"),
                            fillcolor=zn.get("fill_color", "rgba(18, 40, 32, 0.30)"),
                            layer="below",
                        )
                    )

            # FET inner octagonal ring accent
            shapes.append(
                dict(
                    type="circle",
                    x0=-14,
                    y0=-14,
                    x1=14,
                    y1=14,
                    line=dict(color="rgba(53, 217, 154, 0.50)", width=1.6),
                    fillcolor="rgba(13, 31, 24, 0.85)",
                    layer="below",
                )
            )
            # Cricket Oval inner pitch & 30-yd circle
            if active_layer_set is None or "sports_recreation" in active_layer_set:
                shapes.append(
                    dict(
                        type="circle",
                        x0=15,
                        y0=-109,
                        x1=45,
                        y1=-81,
                        line=dict(color="rgba(255, 255, 255, 0.35)", width=1.2, dash="dot"),
                        fillcolor="rgba(22, 163, 106, 0.22)",
                        layer="below",
                    )
                )
                shapes.append(
                    dict(
                        type="rect",
                        x0=28,
                        y0=-101,
                        x1=32,
                        y1=-89,
                        line=dict(color="rgba(217, 119, 6, 0.7)", width=1),
                        fillcolor="rgba(180, 120, 60, 0.55)",
                        layer="below",
                    )
                )
                # Central Sports Playground court markings
                shapes.append(
                    dict(
                        type="rect",
                        x0=50,
                        y0=-15,
                        x1=80,
                        y1=5,
                        line=dict(color="rgba(249, 115, 22, 0.75)", width=1.6),
                        fillcolor="rgba(194, 65, 12, 0.25)",
                        layer="below",
                    )
                )
                # North twin red-clay courts
                for cx0, cx1 in ((46, 55), (57, 66)):
                    shapes.append(
                        dict(
                            type="rect",
                            x0=cx0,
                            y0=-63,
                            x1=cx1,
                            y1=-49,
                            line=dict(color="rgba(249, 115, 22, 0.75)", width=1.3),
                            fillcolor="rgba(180, 83, 9, 0.32)",
                            layer="below",
                        )
                    )

            # Scale bar at SW corner (50 meters schematic)
            shapes.append(
                dict(
                    type="line",
                    x0=-84,
                    y0=156,
                    x1=-34,
                    y1=156,
                    line=dict(color="#9CAFA5", width=3.0),
                    layer="above",
                )
            )

            annotations.extend([
                dict(
                    x=36,
                    y=-156,
                    text="<b>🌳 JAIN Global Campus — Complete 2D Campus Map (88 Locations · 11 Buildings)</b>",
                    font=dict(size=12.5, color="#35D99A"),
                    showarrow=False,
                ),
                dict(
                    x=-76,
                    y=-149,
                    text="<b>🧭 N ↑</b>",
                    font=dict(size=12, color="#F8FAFC"),
                    bgcolor="rgba(13, 31, 24, 0.85)",
                    bordercolor="#35D99A",
                    borderwidth=1,
                    borderpad=4,
                    showarrow=False,
                ),
                dict(
                    x=-59,
                    y=151,
                    text="<b>0 ──── 50 m</b>",
                    font=dict(size=9.5, color="#CBD5E1"),
                    showarrow=False,
                ),
                dict(x=0, y=0, text="<b>FET 5F</b>", font=dict(size=10, color="#60A5FA"), showarrow=False),
                dict(x=108, y=-20, text="<b>Twin Hostels</b>", font=dict(size=9.5, color="#FBBF24"), showarrow=False),
                dict(x=65, y=20, text="<b>Dining Hall</b>", font=dict(size=9.5, color="#FB923C"), showarrow=False),
                dict(x=132, y=32, text="<b>East Academic</b>", font=dict(size=9.5, color="#93C5FD"), showarrow=False),
                dict(x=46, y=144, text="<b>NH-948 Kanakapura Highway</b>", font=dict(size=9.5, color="#94A3B8"), showarrow=False),
            ])

            x_range = [-95, 172]
            y_range = [165, -162]

        else:
            # JAIN All Floors & Outdoor Combined Overview
            plates = [
                (-1, "Complete Outdoor Campus", -88, 165, "#35D99A"),
                (0, "FET Ground (0F)", 215, 295, "#10B981"),
                (1, "FET 1st (1F)", 335, 415, "#38BDF8"),
                (2, "FET 2nd (2F)", 455, 535, "#60A5FA"),
                (3, "FET 3rd (3F)", 575, 655, "#818CF8"),
                (4, "FET 4th (4F HPC)", 695, 775, "#A855F7"),
            ]
            for fl, name, px0, px1, col in plates:
                shapes.append(
                    dict(
                        type="rect",
                        x0=px0,
                        y0=-155 if fl == -1 else -38,
                        x1=px1,
                        y1=155 if fl == -1 else 38,
                        line=dict(color=f"{col}55", width=1.5, dash="dot"),
                        fillcolor="rgba(13, 31, 24, 0.45)",
                        layer="below",
                    )
                )
                annotations.append(
                    dict(
                        x=(px0 + px1) / 2,
                        y=-160 if fl == -1 else 44,
                        text=f"<b>{name}</b>",
                        font=dict(size=10.5, color=col),
                        showarrow=False,
                    )
                )

            x_range = [-95, 790]
            y_range = [-165, 168]

    else:
        # Benchmark 15-Node Topological Reference Map
        if floor_filter is None:
            # Ground Floor Plate Boundary
            shapes.append(
                dict(
                    type="rect",
                    x0=0,
                    y0=5,
                    x1=60,
                    y1=50,
                    line=dict(color="rgba(53, 217, 154, 0.4)", width=1.5, dash="dot"),
                    fillcolor="rgba(18, 40, 32, 0.45)",
                    layer="below",
                )
            )
            annotations.append(
                dict(
                    x=30,
                    y=52,
                    text="<b>Ground Floor (Floor 0) Plate</b>",
                    font=dict(size=13, color="#35D99A"),
                    showarrow=False,
                )
            )

            # First Floor Plate Boundary
            shapes.append(
                dict(
                    type="rect",
                    x0=65,
                    y0=5,
                    x1=125,
                    y1=50,
                    line=dict(color="rgba(96, 165, 250, 0.4)", width=1.5, dash="dot"),
                    fillcolor="rgba(13, 31, 24, 0.45)",
                    layer="below",
                )
            )
            annotations.append(
                dict(
                    x=95,
                    y=52,
                    text="<b>First Floor (Floor 1) Plate</b>",
                    font=dict(size=13, color="#60A5FA"),
                    showarrow=False,
                )
            )

            x_range = [-5, 130]
            y_range = [0, 56]
        else:
            # Isolated single floor view
            floor_name = "Ground Floor (Floor 0)" if floor_filter == 0 else f"Floor {floor_filter}"
            annotations.append(
                dict(
                    x=30,
                    y=48,
                    text=f"<b>{floor_name} - Schematic Indoor Layout</b>",
                    font=dict(size=13, color="#35D99A"),
                    showarrow=False,
                )
            )
            x_range = [0, 60]
            y_range = [5, 52]

    fig.update_layout(
        height=560,
        dragmode="pan",
        margin=dict(l=20, r=20, t=35, b=95),
        xaxis=dict(
            title="Schematic X Coordinate",
            range=x_range,
            showgrid=True,
            gridcolor="rgba(53, 217, 154, 0.08)",
            zeroline=False,
            title_font=dict(color="#9CAFA5", size=11),
            tickfont=dict(color="#9CAFA5", size=10),
        ),
        yaxis=dict(
            title="Schematic Y Coordinate",
            range=y_range,
            showgrid=True,
            gridcolor="rgba(53, 217, 154, 0.08)",
            zeroline=False,
            scaleanchor="x",
            title_font=dict(color="#9CAFA5", size=11),
            tickfont=dict(color="#9CAFA5", size=10),
        ),
        shapes=shapes,
        annotations=annotations,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.15,
            xanchor="center",
            x=0.5,
            font=dict(size=10.5, color="#F8FAFC"),
        ),
        plot_bgcolor="#07130F",
        paper_bgcolor="rgba(13, 31, 24, 0.75)",
    )

    return fig
