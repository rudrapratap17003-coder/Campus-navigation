"""Enhanced Turn-by-Turn Navigation Guidance & Voice Cue Formatter (Phase 19).

Reuses `modules/navigation_instructions.py` geometric calculations and enriches
instructions with junction context, accessible/unverified advisories, safe
fallback wording when turn geometry is ambiguous, and concise Web Speech phrasing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from modules.campus_map import CampusMap
from modules.navigation_instructions import (
    NavigationInstruction,
    format_floor_name,
    generate_turn_by_turn_instructions,
)

# Nodes whose physical ramp/door audit remains explicitly unverified (Phase 18/19 honesty rule)
UNVERIFIED_AUDIT_NODES = {"OUT_DINING_COMPLEX"}


@dataclass
class GuidanceStep:
    """UI- and voice-ready navigation instruction step."""

    step_number: int
    from_id: str
    to_id: str
    from_name: str
    to_name: str
    from_floor: int
    to_floor: int
    action_type: str
    distance: float
    estimated_time: float
    icon: str
    text: str
    voice_text: str
    landmark_hint: str = ""
    is_junction: bool = False
    wheelchair_accessible: bool = True
    has_elevator: bool = False
    has_stairs: bool = False
    has_ramp: bool = False
    accessibility_advisory: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step_number": self.step_number,
            "from_id": self.from_id,
            "to_id": self.to_id,
            "from_name": self.from_name,
            "to_name": self.to_name,
            "from_floor": self.from_floor,
            "to_floor": self.to_floor,
            "action_type": self.action_type,
            "distance": round(self.distance, 1),
            "estimated_time": round(self.estimated_time, 1),
            "icon": self.icon,
            "text": self.text,
            "voice_text": self.voice_text,
            "landmark_hint": self.landmark_hint,
            "is_junction": self.is_junction,
            "wheelchair_accessible": self.wheelchair_accessible,
            "has_elevator": self.has_elevator,
            "has_stairs": self.has_stairs,
            "has_ramp": self.has_ramp,
            "accessibility_advisory": self.accessibility_advisory,
        }


def _short_landmark_name(loc: Dict[str, Any], fallback: str) -> str:
    name = str(loc.get("name", fallback))
    if "(" in name and len(name) > 28:
        return name.split("(", 1)[0].strip()
    return name


def build_phase19_guidance(
    path_nodes: Sequence[str],
    campus_map: CampusMap,
    unverified_node_ids: Optional[set[str]] = None,
) -> List[GuidanceStep]:
    """Generate clean, accessible, voice-ready turn-by-turn guidance from graph connectivity."""
    if not path_nodes or len(path_nodes) < 2:
        return []

    unverified_ids = unverified_node_ids if unverified_node_ids is not None else UNVERIFIED_AUDIT_NODES
    locs_dict = {loc["id"]: loc for loc in campus_map.get_all_locations()}
    edges_dict: Dict[Tuple[str, str], Dict[str, Any]] = {
        (u, v): campus_map.graph[u][v] for u, v in campus_map.graph.edges()
    }
    base_steps: List[NavigationInstruction] = generate_turn_by_turn_instructions(
        path_nodes=list(path_nodes),
        locations_map=locs_dict,
        graph_edges=edges_dict,
    )

    enriched: List[GuidanceStep] = []
    for stp in base_steps:
        u_loc = locs_dict.get(stp.from_id, {})
        v_loc = locs_dict.get(stp.to_id, {})
        deg_u = campus_map.graph.degree[stp.from_id] if stp.from_id in campus_map.graph else 1
        is_junc = deg_u >= 3 and stp.action_type not in ("start", "arrive", "elevator", "stairs")

        v_short = _short_landmark_name(v_loc, stp.to_name)
        u_short = _short_landmark_name(u_loc, stp.from_name)
        v_floor_str = format_floor_name(stp.to_floor)
        dist_int = max(1, int(round(stp.distance))) if stp.distance > 0 else 0

        # Check coordinate separation for safe fallback phrasing when geometry is nearly coincident
        ux, uy = float(u_loc.get("x", 0.0)), float(u_loc.get("y", 0.0))
        vx, vy = float(v_loc.get("x", 0.0)), float(v_loc.get("y", 0.0))
        geom_sep = ((ux - vx) ** 2 + (uy - vy) ** 2) ** 0.5

        advisory: Optional[str] = None
        if stp.from_id in unverified_ids or stp.to_id in unverified_ids:
            advisory = "This pathway or entrance has not yet been physically accessibility-audited."
        elif str(v_loc.get("verification_status", "")).upper() in ("UNVERIFIED", "APPROXIMATE"):
            advisory = "Destination layout status is schematic/approximate; verify local signage on arrival."

        # Construct readable, concise instruction + spoken text
        if stp.action_type == "arrive":
            text = f"Arrived at destination: {stp.to_name} ({v_floor_str})."
            voice = f"You have arrived at {v_short}."
        elif stp.action_type == "elevator":
            text = f"Take the elevator to {v_floor_str} ({v_short})."
            voice = f"Proceed to the elevator and go to {v_floor_str}."
        elif stp.action_type == "stairs":
            dir_word = "up" if stp.to_floor > stp.from_floor else "down"
            text = f"Use the staircase {dir_word} to {v_floor_str} toward {v_short} ({dist_int} m)."
            voice = f"Use the staircase {dir_word} to {v_floor_str}."
        elif stp.action_type == "enter_building":
            via = "via the accessible entrance ramp" if stp.has_ramp else "through the main entrance"
            text = f"Enter {v_loc.get('building', 'FET Building')} {via} toward {v_short} ({dist_int} m)."
            voice = f"Continue for {dist_int} metres and enter {v_short}."
        elif stp.action_type == "exit_building":
            text = f"Exit building onto campus path toward {v_short} ({dist_int} m)."
            voice = f"Exit the building and continue {dist_int} metres toward {v_short}."
        elif stp.action_type == "ramp":
            text = f"Follow the access ramp toward {v_short} ({dist_int} m)."
            voice = f"Follow the access ramp for {dist_int} metres toward {v_short}."
        elif stp.action_type == "turn_right":
            prefix = "At the junction, turn" if is_junc else "Turn"
            text = f"{prefix} right toward {v_short} ({dist_int} m)."
            voice = f"{prefix} right toward {v_short} for {dist_int} metres."
        elif stp.action_type == "turn_left":
            prefix = "At the junction, turn" if is_junc else "Turn"
            text = f"{prefix} left toward {v_short} ({dist_int} m)."
            voice = f"{prefix} left toward {v_short} for {dist_int} metres."
        elif stp.action_type == "turn_around":
            text = f"Turn around and proceed toward {v_short} ({dist_int} m)."
            voice = f"Turn around and continue {dist_int} metres toward {v_short}."
        elif geom_sep < 1e-2 and stp.distance > 0:
            # Safe generic fallback when spatial node coords are coincident
            text = f"Proceed to the next marked waypoint: {v_short} ({dist_int} m)."
            voice = f"Proceed {dist_int} metres to the next marked waypoint, {v_short}."
        elif stp.action_type == "start":
            text = f"Continue straight from {u_short} toward {v_short} ({dist_int} m)."
            voice = f"Continue straight for {dist_int} metres toward {v_short}."
        else:
            prefix = "Through the junction, continue" if is_junc else "Continue"
            text = f"{prefix} straight toward {v_short} ({dist_int} m)."
            voice = f"Continue straight for {dist_int} metres toward {v_short}."

        if stp.action_type == "arrive" and advisory:
            voice = f"{voice} Note: entrance audit is unverified."

        enriched.append(
            GuidanceStep(
                step_number=stp.step_number,
                from_id=stp.from_id,
                to_id=stp.to_id,
                from_name=stp.from_name,
                to_name=stp.to_name,
                from_floor=stp.from_floor,
                to_floor=stp.to_floor,
                action_type=stp.action_type,
                distance=stp.distance,
                estimated_time=stp.estimated_time,
                icon=stp.icon,
                text=text,
                voice_text=voice,
                landmark_hint=v_short,
                is_junction=is_junc,
                wheelchair_accessible=stp.wheelchair_accessible,
                has_elevator=stp.has_elevator,
                has_stairs=stp.has_stairs,
                has_ramp=stp.has_ramp,
                accessibility_advisory=advisory,
            )
        )
    return enriched
