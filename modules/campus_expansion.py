"""Expanded JAIN Global Campus data model, layer filtering, and 2D/3D synchronization utilities."""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from modules.campus_map import (
    CampusMap,
    GraphValidationReport,
    validate_campus_graph,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
JAIN_BASE_DATA_FILE = PROJECT_ROOT / "data" / "jain_global_campus.json"
CAMPUS_EXPANSION_DIR = PROJECT_ROOT / "data" / "campus"

MAP_LAYER_CATALOG: Tuple[Tuple[str, str], ...] = (
    ("all_campus", "All Campus"),
    ("academic_buildings", "Academic Buildings"),
    ("hostels", "Hostels"),
    ("food_dining", "Food & Dining"),
    ("sports_recreation", "Sports & Recreation"),
    ("roads", "Roads"),
    ("pedestrian_pathways", "Pedestrian Pathways"),
    ("parking", "Parking"),
    ("accessibility_infrastructure", "Accessibility Infrastructure"),
    ("gardens_open_spaces", "Gardens & Open Spaces"),
)

_CATEGORY_TO_DEFAULT_LAYER: Dict[str, str] = {
    "classroom": "academic_buildings",
    "lab": "academic_buildings",
    "library": "academic_buildings",
    "auditorium": "academic_buildings",
    "office": "academic_buildings",
    "academic": "academic_buildings",
    "admin": "academic_buildings",
    "elevator": "accessibility_infrastructure",
    "ramp": "accessibility_infrastructure",
    "restroom": "accessibility_infrastructure",
    "stairs": "academic_buildings",
    "entrance": "accessibility_infrastructure",
    "parking": "parking",
    "cafeteria": "food_dining",
    "dining": "food_dining",
    "sports": "sports_recreation",
    "residential": "hostels",
    "garden": "gardens_open_spaces",
    "lobby": "gardens_open_spaces",
}

_BUNDLE_CACHE: Optional[Dict[str, Any]] = None
_JAIN_BASE_RAW_CACHE: Optional[Dict[str, Any]] = None


def _read_json(path: Path) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_campus_expansion_bundle(use_cache: bool = True) -> Dict[str, Any]:
    """Load the structured modular JAIN campus expansion JSON files."""
    global _BUNDLE_CACHE
    if use_cache and _BUNDLE_CACHE is not None:
        return copy.deepcopy(_BUNDLE_CACHE)

    bundle = {
        "config": _read_json(CAMPUS_EXPANSION_DIR / "campus_config.json"),
        "boundaries": _read_json(CAMPUS_EXPANSION_DIR / "campus_boundaries.json"),
        "buildings": _read_json(CAMPUS_EXPANSION_DIR / "campus_buildings.json"),
        "facilities": _read_json(CAMPUS_EXPANSION_DIR / "campus_facilities.json"),
        "pathways": _read_json(CAMPUS_EXPANSION_DIR / "campus_pathways.json"),
        "entrances": _read_json(CAMPUS_EXPANSION_DIR / "campus_entrances.json"),
        "accessibility": _read_json(CAMPUS_EXPANSION_DIR / "campus_accessibility.json"),
        "landmarks": _read_json(CAMPUS_EXPANSION_DIR / "campus_landmarks.json"),
    }
    if use_cache:
        _BUNDLE_CACHE = copy.deepcopy(bundle)
    return bundle


def _load_base_jain_raw(use_cache: bool = True) -> Dict[str, Any]:
    """Read and optionally cache base JAIN Global Campus JSON payload."""
    global _JAIN_BASE_RAW_CACHE
    if use_cache and _JAIN_BASE_RAW_CACHE is not None:
        return _JAIN_BASE_RAW_CACHE
    data = _read_json(JAIN_BASE_DATA_FILE)
    if use_cache:
        _JAIN_BASE_RAW_CACHE = data
    return data


def infer_location_layer(loc: Dict[str, Any], base_outdoor_map: Optional[Dict[str, Dict[str, str]]] = None) -> str:
    """Resolve canonical interactive map layer ID for a location node."""
    explicit = loc.get("layer")
    if explicit:
        return str(explicit)

    loc_id = str(loc.get("id", ""))
    if base_outdoor_map and loc_id in base_outdoor_map:
        return str(base_outdoor_map[loc_id].get("layer", "gardens_open_spaces"))

    floor = int(loc.get("floor", 0))
    category = str(loc.get("category", "other")).lower()
    if floor >= 0:
        if category in ("elevator", "restroom", "ramp"):
            return "accessibility_infrastructure"
        return "academic_buildings"

    return _CATEGORY_TO_DEFAULT_LAYER.get(category, "gardens_open_spaces")


def load_expanded_campus_map(use_cache: bool = True) -> CampusMap:
    """Load the complete JAIN Global Campus map combining 79 core nodes with Phase 17 outdoor assets.

    Preserves all 79 core nodes and 106 baseline pathways unchanged while cleanly layering
    aerial-verified sports courts, parkland, retention pond, east academic complex,
    west parking/substation, north hostel cluster, campus roads, and zone boundaries.
    """
    global _BUNDLE_CACHE
    if use_cache and _BUNDLE_CACHE is not None:
        bundle = _BUNDLE_CACHE
    else:
        bundle = load_campus_expansion_bundle(use_cache=use_cache)
    raw_data = _load_base_jain_raw(use_cache=use_cache)

    fac_data = bundle["facilities"]
    base_outdoor_map: Dict[str, Dict[str, str]] = fac_data.get("base_outdoor_layer_map", {})

    merged_locations: List[Dict[str, Any]] = []
    seen_ids: Set[str] = set()

    for loc in raw_data.get("locations", []):
        item = loc.copy()
        loc_id = item["id"]
        item["layer"] = infer_location_layer(item, base_outdoor_map)
        if loc_id in base_outdoor_map and "building_id" not in item:
            item["building_id"] = base_outdoor_map[loc_id].get("building_id")
        elif int(item.get("floor", 0)) >= 0:
            item.setdefault("building_id", "BLD_FET")
            item.setdefault("tier", 1)
        merged_locations.append(item)
        seen_ids.add(loc_id)

    for extra_loc in fac_data.get("additional_locations", []):
        if extra_loc["id"] not in seen_ids:
            item = extra_loc.copy()
            item["layer"] = infer_location_layer(item, base_outdoor_map)
            item.setdefault("tier", 2 if str(item.get("building_id", "")).startswith("BLD_") else 3)
            merged_locations.append(item)
            seen_ids.add(item["id"])

    merged_connections: List[Dict[str, Any]] = [c.copy() for c in raw_data.get("connections", [])]
    seen_pairs: Set[Tuple[str, str]] = {
        (min(c["source"], c["destination"]), max(c["source"], c["destination"]))
        for c in merged_connections
    }
    for extra_conn in bundle["pathways"].get("additional_connections", []):
        pair = (
            min(extra_conn["source"], extra_conn["destination"]),
            max(extra_conn["source"], extra_conn["destination"]),
        )
        if pair not in seen_pairs:
            merged_connections.append(extra_conn.copy())
            seen_pairs.add(pair)

    merged_payload: Dict[str, Any] = {
        "_metadata": copy.deepcopy(raw_data.get("_metadata", {})),
        "buildings": copy.deepcopy(bundle["buildings"].get("buildings", [])),
        "locations": merged_locations,
        "connections": merged_connections,
        "expansion": {
            "config": bundle["config"],
            "campus_outer_boundary": bundle["boundaries"].get("campus_outer_boundary", []),
            "zones": bundle["boundaries"].get("zones", []),
            "roads": bundle["pathways"].get("roads", []),
            "entrances": bundle["entrances"].get("entrances", []),
            "accessibility_features": bundle["accessibility"].get("accessibility_features", []),
            "stepped_barriers": bundle["accessibility"].get("stepped_barriers", []),
            "landmarks": bundle["landmarks"].get("landmarks", []),
            "water_features": bundle["landmarks"].get("water_features", []),
        },
    }
    merged_payload["_metadata"]["expanded_locations_count"] = len(merged_locations)
    merged_payload["_metadata"]["expanded_connections_count"] = len(merged_connections)
    merged_payload["_metadata"]["phase"] = "Phase 17 - Complete JAIN Global Campus Digital Twin"

    cmap = CampusMap()
    cmap.data_path = JAIN_BASE_DATA_FILE
    cmap.load_from_dict(merged_payload)
    return cmap


def get_campus_buildings(campus_map: Optional[CampusMap] = None) -> List[Dict[str, Any]]:
    """Return ordered list of campus buildings (Tier 1 -> Tier 2 -> Tier 3)."""
    if campus_map is not None and getattr(campus_map, "_raw_data", None):
        blds = campus_map._raw_data.get("buildings")
        if isinstance(blds, list) and len(blds) > 0:
            return sorted(copy.deepcopy(blds), key=lambda b: (int(b.get("tier", 3)), str(b.get("name", ""))))
    bundle = load_campus_expansion_bundle()
    return sorted(
        copy.deepcopy(bundle["buildings"].get("buildings", [])),
        key=lambda b: (int(b.get("tier", 3)), str(b.get("name", ""))),
    )


def location_to_3d_coords(loc: Dict[str, Any]) -> Tuple[float, float, float]:
    """Deterministic coordinate transform matching jain_digital_twin FLOOR_ELEVATIONS."""
    x = round(float(loc.get("x", 0.0)), 3)
    z = round(float(loc.get("y", 0.0)), 3)
    floor = int(loc.get("floor", 0))
    y_elev = 0.0 if floor < 0 else round(0.5 + floor * 6.0, 3)
    return x, y_elev, z


def get_nearby_facilities(
    anchor_id: str,
    campus_map: Optional[CampusMap] = None,
    max_radius_m: float = 110.0,
    limit: int = 8,
    outdoor_only: bool = True,
) -> List[Dict[str, Any]]:
    """Find nearest facilities around a building ID or location ID sorted by campus metric distance."""
    cmap = campus_map or load_expanded_campus_map()
    bundle = load_campus_expansion_bundle()
    buildings = {b["id"]: b for b in bundle["buildings"].get("buildings", [])}

    ax: Optional[float] = None
    ay: Optional[float] = None
    skip_id = anchor_id

    if anchor_id in buildings:
        b = buildings[anchor_id]
        ax = float(b["center_x"])
        ay = float(b["center_z"])
        skip_id = str(b.get("primary_node_id", anchor_id))
    else:
        loc = cmap.get_location(anchor_id)
        if loc:
            ax = float(loc["x"])
            ay = float(loc["y"])

    if ax is None or ay is None:
        return []

    results: List[Dict[str, Any]] = []
    for loc in cmap.get_all_locations():
        lid = loc["id"]
        if lid == anchor_id or lid == skip_id:
            continue
        if outdoor_only and int(loc.get("floor", 0)) >= 0:
            continue
        dist = math.hypot(float(loc["x"]) - ax, float(loc["y"]) - ay)
        if dist <= max_radius_m:
            results.append(
                {
                    "id": lid,
                    "name": loc["name"],
                    "category": loc.get("category", "other"),
                    "floor": int(loc.get("floor", -1)),
                    "distance_m": round(dist, 1),
                    "wheelchair_accessible": bool(loc.get("wheelchair_accessible", True)),
                    "layer": loc.get("layer", "gardens_open_spaces"),
                    "verification_status": loc.get("verification_status", "APPROXIMATE"),
                }
            )
    results.sort(key=lambda r: (r["distance_m"], r["name"]))
    return results[:limit]


def get_building_details(
    building_or_node_id: str,
    campus_map: Optional[CampusMap] = None,
) -> Optional[Dict[str, Any]]:
    """Retrieve structured inspection metadata for any campus building or outdoor location."""
    cmap = campus_map or load_expanded_campus_map()
    bundle = load_campus_expansion_bundle()
    buildings = bundle["buildings"].get("buildings", [])
    entrances_by_node = {e["node_id"]: e for e in bundle["entrances"].get("entrances", [])}

    selected_bld: Optional[Dict[str, Any]] = None
    for b in buildings:
        if (
            b["id"] == building_or_node_id
            or b.get("primary_node_id") == building_or_node_id
            or building_or_node_id in b.get("entrance_node_ids", [])
        ):
            selected_bld = copy.deepcopy(b)
            break

    loc = cmap.get_location(building_or_node_id)
    if selected_bld is None and loc is None:
        return None

    if selected_bld is not None:
        primary_id = str(selected_bld.get("primary_node_id", building_or_node_id))
        primary_loc = cmap.get_location(primary_id) or loc or {}
        indoor_rooms = [
            l for l in cmap.get_all_locations() if int(l.get("floor", -1)) >= 0
        ] if selected_bld["id"] == "BLD_FET" else []
        nearby = get_nearby_facilities(selected_bld["id"], cmap, max_radius_m=120.0, limit=6)
        ent_details = [
            entrances_by_node[eid]
            for eid in selected_bld.get("entrance_node_ids", [])
            if eid in entrances_by_node
        ]
        coords_2d = (
            float(selected_bld["center_x"]),
            float(selected_bld["center_z"]),
        )
        return {
            "id": selected_bld["id"],
            "primary_node_id": primary_id,
            "name": selected_bld["name"],
            "short_label": selected_bld.get("short_label", selected_bld["name"]),
            "category": selected_bld.get("category", "academic"),
            "layer": selected_bld.get("layer", "academic_buildings"),
            "tier": int(selected_bld.get("tier", 2)),
            "floors": int(selected_bld.get("floors", 1)),
            "floor_list": selected_bld.get("floor_list", []),
            "indoor_navigation_supported": bool(selected_bld.get("indoor_navigation_supported", False)),
            "indoor_rooms_count": len(indoor_rooms),
            "coords_2d": coords_2d,
            "coords_3d": (coords_2d[0], round(float(selected_bld.get("height", 8.0)) * 0.5, 2), coords_2d[1]),
            "wheelchair_accessible": bool(primary_loc.get("wheelchair_accessible", True)),
            "entrances": ent_details,
            "accessible_entrance_ids": selected_bld.get("accessible_entrance_ids", []),
            "nearby_facilities": nearby,
            "description": selected_bld.get("description", ""),
            "verification_status": selected_bld.get("verification_status", "IMAGE_DERIVED"),
            "verification_source": selected_bld.get("verification_source", ""),
            "confidence_level": selected_bld.get("confidence_level", "Moderate"),
        }

    assert loc is not None
    x3, y3, z3 = location_to_3d_coords(loc)
    nearby = get_nearby_facilities(loc["id"], cmap, max_radius_m=110.0, limit=6)
    return {
        "id": loc["id"],
        "primary_node_id": loc["id"],
        "name": loc["name"],
        "short_label": loc["name"],
        "category": loc.get("category", "other"),
        "layer": infer_location_layer(loc),
        "tier": int(loc.get("tier", 2 if int(loc.get("floor", -1)) < 0 else 1)),
        "floors": 5 if loc.get("building") == "FET Engineering" else 1,
        "floor_list": [int(loc.get("floor", -1))],
        "indoor_navigation_supported": int(loc.get("floor", -1)) >= 0,
        "indoor_rooms_count": 0,
        "coords_2d": (float(loc["x"]), float(loc["y"])),
        "coords_3d": (x3, y3, z3),
        "wheelchair_accessible": bool(loc.get("wheelchair_accessible", True)),
        "entrances": [entrances_by_node[loc["id"]]] if loc["id"] in entrances_by_node else [],
        "accessible_entrance_ids": [loc["id"]] if loc.get("wheelchair_accessible") else [],
        "nearby_facilities": nearby,
        "description": loc.get("verification_notes", ""),
        "verification_status": loc.get("verification_status", "APPROXIMATE"),
        "verification_source": loc.get("verification_source", ""),
        "confidence_level": loc.get("confidence_level", "Moderate"),
    }


def filter_locations_by_layers(
    campus_map: CampusMap,
    active_layers: Optional[Iterable[str]] = None,
) -> Set[str]:
    """Filter location IDs by active interactive map layers."""
    if active_layers is None:
        return set(campus_map.locations.keys())
    layer_set = {str(x).strip().lower() for x in active_layers}
    if not layer_set:
        return set()
    if "all_campus" in layer_set:
        return set(campus_map.locations.keys())

    fac = load_campus_expansion_bundle()["facilities"]
    base_outdoor_map = fac.get("base_outdoor_layer_map", {})
    matched: Set[str] = set()
    for loc in campus_map.get_all_locations():
        if infer_location_layer(loc, base_outdoor_map) in layer_set:
            matched.add(loc["id"])
    return matched


def compute_campus_expansion_stats(campus_map: Optional[CampusMap] = None) -> Dict[str, Any]:
    """Compute aggregate analytics for the complete JAIN Global Campus expansion."""
    cmap = campus_map or load_expanded_campus_map()
    locs = cmap.get_all_locations()
    conns = cmap.connections
    buildings = get_campus_buildings(cmap)
    bundle = load_campus_expansion_bundle()

    indoor = [l for l in locs if int(l.get("floor", 0)) >= 0]
    outdoor = [l for l in locs if int(l.get("floor", 0)) < 0]
    wc_locs = [l for l in locs if l.get("wheelchair_accessible")]
    wc_conns = [c for c in conns if c.get("wheelchair_accessible")]

    status_counts: Dict[str, int] = {}
    for l in locs:
        st_val = str(l.get("verification_status", "APPROXIMATE"))
        status_counts[st_val] = status_counts.get(st_val, 0) + 1

    edge_status_counts: Dict[str, int] = {}
    for c in conns:
        st_val = str(c.get("verification_status", "APPROXIMATE"))
        edge_status_counts[st_val] = edge_status_counts.get(st_val, 0) + 1

    return {
        "total_locations": len(locs),
        "indoor_locations": len(indoor),
        "outdoor_locations": len(outdoor),
        "total_pathways": len(conns),
        "total_buildings": len(buildings),
        "indoor_navigable_buildings": sum(1 for b in buildings if b.get("indoor_navigation_supported")),
        "exterior_modeled_buildings": sum(1 for b in buildings if not b.get("indoor_navigation_supported")),
        "hostel_complexes": sum(1 for b in buildings if b.get("category") == "residential"),
        "dining_facilities": sum(1 for b in buildings if b.get("category") == "dining"),
        "sports_recreation_zones": sum(1 for l in locs if l.get("category") == "sports"),
        "garden_open_space_zones": sum(1 for l in locs if l.get("category") in ("garden", "lobby") and int(l.get("floor", 0)) < 0),
        "parking_zones": sum(1 for l in locs if l.get("category") == "parking"),
        "roads_count": len(bundle["pathways"].get("roads", [])),
        "wheelchair_accessible_nodes": len(wc_locs),
        "wheelchair_accessible_pathways": len(wc_conns),
        "node_verification_counts": status_counts,
        "edge_verification_counts": edge_status_counts,
    }


def validate_coordinate_consistency(campus_map: Optional[CampusMap] = None) -> Dict[str, Any]:
    """Validate 2D-to-3D transform precision and graph connectivity across the expanded campus."""
    cmap = campus_map or load_expanded_campus_map()
    report: GraphValidationReport = validate_campus_graph(cmap)

    transform_errors: List[str] = []
    for loc in cmap.get_all_locations():
        x2, y2 = float(loc["x"]), float(loc["y"])
        x3, y3, z3 = location_to_3d_coords(loc)
        if abs(x2 - x3) > 1e-4 or abs(y2 - z3) > 1e-4:
            transform_errors.append(f"{loc['id']}: 2D ({x2},{y2}) != 3D XZ ({x3},{z3})")
        if int(loc.get("floor", -1)) >= 0 and y3 < 0.5:
            transform_errors.append(f"{loc['id']}: indoor floor node elevation < 0.5 ({y3})")

    return {
        "graph_report": report.to_dict(),
        "transform_errors": transform_errors,
        "is_consistent": bool(report.is_valid and len(transform_errors) == 0),
        "checked_locations": len(cmap.locations),
    }


def load_baseline_jain_map() -> CampusMap:
    """Explicit alias returning the strict 79-node JAIN Global Campus baseline."""
    return CampusMap(JAIN_BASE_DATA_FILE)


def resolve_sync_target_ids(
    target_id: Optional[str],
    campus_map: Optional[CampusMap] = None,
) -> Dict[str, Optional[str]]:
    """Resolve either a building ID or location ID into canonical synchronized IDs."""
    if not target_id:
        return {"target_id": None, "location_id": None, "building_id": None}
    cmap = campus_map or load_expanded_campus_map()
    details = get_building_details(str(target_id), cmap)
    loc = cmap.get_location(str(target_id))

    building_id: Optional[str] = None
    location_id: Optional[str] = None
    if details:
        bid = str(details.get("id", ""))
        if bid.startswith("BLD_"):
            building_id = bid
        location_id = str(details.get("primary_node_id") or target_id)
    if loc is not None:
        location_id = loc["id"]
        if not building_id and loc.get("building_id"):
            building_id = str(loc.get("building_id"))
        elif not building_id and int(loc.get("floor", -1)) >= 0:
            building_id = "BLD_FET"

    return {
        "target_id": str(target_id),
        "location_id": location_id,
        "building_id": building_id,
    }


def find_matching_dropdown_label(
    token: Optional[str],
    options: Sequence[str],
) -> Optional[str]:
    """Match a canonical ID token cleanly against formatted Streamlit selectbox labels."""
    if not token or not options:
        return None
    clean_tok = str(token).strip()
    exact_patterns = (f"({clean_tok})", f"[{clean_tok}]")
    for lbl in options:
        if any(pat in lbl for pat in exact_patterns):
            return lbl
    for lbl in options:
        if clean_tok in lbl:
            return lbl
    return None

