"""Intelligent Route Recalculation & Verified Accessibility Enforcement Engine (Phase 19).

Handles:
- Route modes (`standard`, `wheelchair`, `step_free`, `shortest_verified_accessible`).
- Off-route hysteresis, GPS confidence gating, and anti-loop rerouting cooldown.
- Dynamic obstacle removal & synchronization across 2D, 3D, and Live Navigation UI.
- Honest warnings when a route includes pathways/ramps without completed physical audit.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from modules.accessibility import AccessibilityEngine
from modules.campus_map import CampusMap
from modules.navigation_guidance import GuidanceStep, UNVERIFIED_AUDIT_NODES, build_phase19_guidance
from modules.obstacle_manager import ObstacleManager
from modules.position_tracking import (
    GPS_LOW_ACCURACY,
    GPS_SIGNAL_LOST,
    PERMISSION_DENIED,
    LOCATION_UNAVAILABLE,
    PositionFix,
    evaluate_position_on_route,
)
from modules.route_finder import RouteFinder, RouteResult

# Standardized Rerouting States (Phase 19.7)
ROUTE_ACTIVE = "ROUTE ACTIVE"
DEVIATION_DETECTED = "DEVIATION DETECTED"
RECOMPUTING = "RECOMPUTING"
NEW_ROUTE_READY = "NEW ROUTE READY"
NO_ALTERNATIVE_ROUTE = "NO ALTERNATIVE ROUTE"
POSITION_NEEDS_CONFIRMATION = "POSITION NEEDS CONFIRMATION"

ROUTE_MODES: Tuple[Tuple[str, str], ...] = (
    ("wheelchair", "Wheelchair-Accessible Route"),
    ("step_free", "Step-Free Route"),
    ("shortest_verified_accessible", "Shortest Verified Accessible Route"),
    ("standard", "Standard Pedestrian Route"),
)


@dataclass
class RecalculationOutcome:
    """Result returned by `RouteRecalculationEngine` after route eval or recomputation."""

    state: str
    rerouted: bool = False
    reason: str = ""
    route_result: Optional[RouteResult] = None
    guidance_steps: List[GuidanceStep] = field(default_factory=list)
    progress_eval: Dict[str, Any] = field(default_factory=dict)
    accessibility_warnings: List[str] = field(default_factory=list)
    contains_unverified_segments: bool = False
    route_mode: str = "wheelchair"


def _extract_unverified_edge_set(campus_map: CampusMap) -> Set[Tuple[str, str]]:
    """Collect undirected edges carrying explicit UNVERIFIED physical audit status or unverified targets."""
    blocked: Set[Tuple[str, str]] = set()
    for u, v, data in campus_map.graph.edges(data=True):
        edge_verif = str(data.get("verification_status", "")).upper()
        if (
            edge_verif == "UNVERIFIED"
            or u in UNVERIFIED_AUDIT_NODES
            or v in UNVERIFIED_AUDIT_NODES
        ):
            blocked.add((u, v))
            blocked.add((v, u))
    return blocked


def find_mode_aware_route(
    campus_map: CampusMap,
    route_finder: RouteFinder,
    source_id: str,
    destination_id: str,
    route_mode: str = "wheelchair",
    algorithm: str = "dijkstra",
    optimize_for: str = "distance",
    obstacle_manager: Optional[ObstacleManager] = None,
) -> Dict[str, Any]:
    """Compute a route respecting the selected accessibility mode and active verified obstacles."""
    mode = str(route_mode or "wheelchair").lower()
    wheelchair_flag = mode in ("wheelchair", "step_free", "shortest_verified_accessible")

    blocked_edges: Set[Tuple[str, str]] = set()
    if obstacle_manager:
        try:
            blocked_edges |= set(obstacle_manager.get_active_blocked_edges())
        except Exception:
            pass

    if mode == "shortest_verified_accessible":
        blocked_edges |= _extract_unverified_edge_set(campus_map)

    route_res = route_finder.find_route(
        source=source_id,
        destination=destination_id,
        algorithm=algorithm,
        optimize_for=optimize_for,
        wheelchair_accessible=wheelchair_flag,
        blocked_edges=blocked_edges or None,
    )

    warnings: List[str] = []
    contains_unverified = False

    if not route_res.success:
        if mode == "shortest_verified_accessible":
            warnings.append(
                "No strictly physically-audited accessible route could be confirmed under verified-only constraints."
            )
        return {
            "route": route_res,
            "guidance": [],
            "warnings": warnings,
            "contains_unverified_segments": False,
            "route_mode": mode,
        }

    # Inspect path nodes & edges for unverified physical audits (e.g. Canteen schematic ramp)
    for idx in range(len(route_res.path)):
        nid = route_res.path[idx]
        if nid in UNVERIFIED_AUDIT_NODES:
            contains_unverified = True
            warnings.append(
                "This pathway has not yet been physically accessibility-audited (SBMJCE Dining Complex schematic ramp / clear door width pending field measurement)."
            )
        if idx < len(route_res.path) - 1:
            u, v = route_res.path[idx], route_res.path[idx + 1]
            edata = campus_map.graph.get_edge_data(u, v) or {}
            if str(edata.get("verification_status", "")).upper() == "UNVERIFIED":
                contains_unverified = True
                warnings.append(f"Pathway segment {u} -> {v} has not yet been physically accessibility-audited.")

    # Dedup warnings preserving order
    unique_warnings = list(dict.fromkeys(warnings))
    acc_engine = AccessibilityEngine(campus_map)
    acc_eval = acc_engine.evaluate_route_accessibility(route_res)
    for w in acc_eval.warnings:
        if w not in unique_warnings:
            unique_warnings.append(w)

    guidance = build_phase19_guidance(route_res.path, campus_map)
    return {
        "route": route_res,
        "guidance": guidance,
        "warnings": unique_warnings,
        "contains_unverified_segments": contains_unverified,
        "accessibility_eval": acc_eval,
        "route_mode": mode,
    }


def pick_closest_rejoin_node(
    fix: PositionFix,
    campus_map: CampusMap,
    blocked_nodes: Optional[Set[str]] = None,
) -> Optional[str]:
    """Resolve the safest trustworthy graph node from a position fix (matching floor preferred)."""
    if fix.matched_location_id and campus_map.get_location(fix.matched_location_id):
        if not blocked_nodes or fix.matched_location_id not in blocked_nodes:
            return fix.matched_location_id

    if fix.campus_x is None or fix.campus_z is None:
        return None

    best_id: Optional[str] = None
    best_dist = 1e9
    for loc in campus_map.get_all_locations():
        nid = str(loc["id"])
        if blocked_nodes and nid in blocked_nodes:
            continue
        loc_fl = int(loc.get("floor", -1))
        if fix.floor != -99 and loc_fl != fix.floor:
            continue
        d = ((float(loc["x"]) - float(fix.campus_x)) ** 2 + (float(loc["y"]) - float(fix.campus_z)) ** 2) ** 0.5
        if d < best_dist:
            best_dist = d
            best_id = nid
    return best_id


class RouteRecalculationEngine:
    """Anti-loop automatic rerouting coordinator driven by obstacles and verified position drift."""

    def __init__(
        self,
        cooldown_seconds: float = 12.0,
        consecutive_off_route_threshold: int = 2,
        max_accuracy_for_reroute_m: float = 28.0,
        off_route_threshold_m: float = 22.0,
    ) -> None:
        self.cooldown_seconds = cooldown_seconds
        self.consecutive_off_route_threshold = consecutive_off_route_threshold
        self.max_accuracy_for_reroute_m = max_accuracy_for_reroute_m
        self.off_route_threshold_m = off_route_threshold_m
        self.last_reroute_at: float = -1e9
        self.consecutive_off_route_count: int = 0
        self.reroute_count: int = 0
        self.is_recomputing: bool = False
        self.last_state: str = ROUTE_ACTIVE
        self.last_reason: str = ""

    def reset(self) -> None:
        self.consecutive_off_route_count = 0
        self.is_recomputing = False
        self.last_state = ROUTE_ACTIVE
        self.last_reason = ""

    def evaluate_and_reroute(
        self,
        campus_map: CampusMap,
        route_finder: RouteFinder,
        current_path: List[str],
        destination_id: str,
        fix: Optional[PositionFix],
        route_mode: str = "wheelchair",
        algorithm: str = "dijkstra",
        optimize_for: str = "distance",
        obstacle_manager: Optional[ObstacleManager] = None,
        destination_changed: bool = False,
        now_s: Optional[float] = None,
    ) -> RecalculationOutcome:
        """Inspect active obstacles and user deviation; recompute route only when safe & warranted."""
        curr_t = now_s if now_s is not None else time.time()
        if not current_path or len(current_path) < 2:
            self.last_state = NO_ALTERNATIVE_ROUTE
            return RecalculationOutcome(
                state=NO_ALTERNATIVE_ROUTE,
                rerouted=False,
                reason="No active route is currently set.",
                route_mode=route_mode,
            )

        # 1. Check active verified obstacles along current path
        blocked_edges: Set[Tuple[str, str]] = set()
        if obstacle_manager:
            try:
                blocked_edges = set(obstacle_manager.get_active_blocked_edges())
            except Exception:
                blocked_edges = set()

        blocked_segment: Optional[Tuple[str, str]] = None
        for i in range(len(current_path) - 1):
            pair = (current_path[i], current_path[i + 1])
            if pair in blocked_edges or (pair[1], pair[0]) in blocked_edges:
                blocked_segment = pair
                break

        # 2. Evaluate position against active path
        prog = evaluate_position_on_route(
            fix=fix,
            path=current_path,
            campus_map=campus_map,
            off_route_threshold_m=self.off_route_threshold_m,
            max_accuracy_for_matching_m=max(45.0, self.max_accuracy_for_reroute_m),
        )
        mstate = prog.get("match_state")

        # Low-confidence / uncertain GPS must NEVER trigger silent rerouting on its own
        low_conf_gps = (
            fix is not None
            and fix.source_type in ("gps", "simulated_test")
            and (
                fix.status in (GPS_LOW_ACCURACY, GPS_SIGNAL_LOST, PERMISSION_DENIED, LOCATION_UNAVAILABLE)
                or (fix.accuracy_m is not None and fix.accuracy_m > self.max_accuracy_for_reroute_m)
            )
        )

        # Immediate trigger reasons: blocked edge, destination changed, OR confirmed discrete/high-conf off-route
        must_reroute = False
        trigger_reason = ""

        if destination_changed:
            must_reroute = True
            trigger_reason = f"Destination updated to '{destination_id}'."
            self.consecutive_off_route_count = 0
        elif blocked_segment is not None:
            must_reroute = True
            trigger_reason = f"Pathway blocked between {blocked_segment[0]} and {blocked_segment[1]} due to verified obstacle."
            self.consecutive_off_route_count = 0
        elif mstate == "OFF_ROUTE":
            if low_conf_gps or fix is None:
                self.consecutive_off_route_count = 0
                self.last_state = POSITION_NEEDS_CONFIRMATION
                self.last_reason = (
                    "GPS confidence is too low to confirm route deviation. Confirm location via QR checkpoint or manual selector before rerouting."
                )
                return RecalculationOutcome(
                    state=POSITION_NEEDS_CONFIRMATION,
                    rerouted=False,
                    reason=self.last_reason,
                    progress_eval=prog,
                    route_mode=route_mode,
                )

            if fix.source_type in ("qr_checkpoint", "manual"):
                # Discrete confirmation off active path triggers immediately
                must_reroute = True
                trigger_reason = f"Confirmed position ({fix.matched_location_id or fix.status}) is off the planned route."
            else:
                self.consecutive_off_route_count += 1
                if self.consecutive_off_route_count < self.consecutive_off_route_threshold:
                    self.last_state = DEVIATION_DETECTED
                    self.last_reason = (
                        f"Possible off-route deviation detected ({prog.get('deviation_m')} m); awaiting confirmation reading."
                    )
                    return RecalculationOutcome(
                        state=DEVIATION_DETECTED,
                        rerouted=False,
                        reason=self.last_reason,
                        progress_eval=prog,
                        route_mode=route_mode,
                    )
                must_reroute = True
                trigger_reason = f"User deviated {prog.get('deviation_m')} m off the planned route."
        else:
            self.consecutive_off_route_count = 0
            if mstate == "LOW_CONFIDENCE_HOLD" and low_conf_gps:
                self.last_state = POSITION_NEEDS_CONFIRMATION
                self.last_reason = prog.get("reason", "GPS signal uncertain; holding progress.")
                return RecalculationOutcome(
                    state=POSITION_NEEDS_CONFIRMATION,
                    rerouted=False,
                    reason=self.last_reason,
                    progress_eval=prog,
                    route_mode=route_mode,
                )
            self.last_state = ROUTE_ACTIVE
            self.last_reason = prog.get("reason", "On planned route.")
            return RecalculationOutcome(
                state=ROUTE_ACTIVE,
                rerouted=False,
                reason=self.last_reason,
                progress_eval=prog,
                route_mode=route_mode,
            )

        # 3. Anti-loop cooldown (applies to repeated GPS deviation triggers; obstacles/destination bypass cooldown)
        if blocked_segment is None and not destination_changed:
            elapsed = curr_t - self.last_reroute_at
            if elapsed < self.cooldown_seconds:
                self.last_state = DEVIATION_DETECTED
                return RecalculationOutcome(
                    state=DEVIATION_DETECTED,
                    rerouted=False,
                    reason=f"Rerouting cooldown active ({int(self.cooldown_seconds - elapsed)}s remaining) to prevent loop.",
                    progress_eval=prog,
                    route_mode=route_mode,
                )

        # 4. Determine most trustworthy starting node for recalculation
        if low_conf_gps and blocked_segment is None and not destination_changed:
            self.last_state = POSITION_NEEDS_CONFIRMATION
            return RecalculationOutcome(
                state=POSITION_NEEDS_CONFIRMATION,
                rerouted=False,
                reason="Uncertain position cannot safely initiate rerouting; confirm starting location.",
                progress_eval=prog,
                route_mode=route_mode,
            )

        rejoin_source: Optional[str] = None
        if fix is not None and not low_conf_gps:
            rejoin_source = pick_closest_rejoin_node(fix, campus_map)
        if not rejoin_source:
            step_idx = min(int(prog.get("matched_step_index", 0)), len(current_path) - 1)
            rejoin_source = current_path[step_idx]

        # Recompute safely using mode-aware pathfinder
        self.is_recomputing = True
        try:
            res_bundle = find_mode_aware_route(
                campus_map=campus_map,
                route_finder=route_finder,
                source_id=rejoin_source,
                destination_id=destination_id,
                route_mode=route_mode,
                algorithm=algorithm,
                optimize_for=optimize_for,
                obstacle_manager=obstacle_manager,
            )
            new_route: RouteResult = res_bundle["route"]
            if not new_route or not new_route.success:
                self.last_state = NO_ALTERNATIVE_ROUTE
                self.last_reason = (
                    new_route.error_message
                    if new_route and new_route.error_message
                    else f"No accessible alternative route found from {rejoin_source} to {destination_id}."
                )
                return RecalculationOutcome(
                    state=NO_ALTERNATIVE_ROUTE,
                    rerouted=False,
                    reason=self.last_reason,
                    route_result=new_route,
                    accessibility_warnings=res_bundle.get("warnings", []),
                    contains_unverified_segments=res_bundle.get("contains_unverified_segments", False),
                    route_mode=route_mode,
                )

            self.last_reroute_at = curr_t
            self.consecutive_off_route_count = 0
            self.reroute_count += 1
            self.last_state = NEW_ROUTE_READY
            self.last_reason = trigger_reason
            new_prog = evaluate_position_on_route(fix, new_route.path, campus_map)
            return RecalculationOutcome(
                state=NEW_ROUTE_READY,
                rerouted=True,
                reason=trigger_reason,
                route_result=new_route,
                guidance_steps=res_bundle["guidance"],
                progress_eval=new_prog,
                accessibility_warnings=res_bundle.get("warnings", []),
                contains_unverified_segments=res_bundle.get("contains_unverified_segments", False),
                route_mode=route_mode,
            )
        finally:
            self.is_recomputing = False
