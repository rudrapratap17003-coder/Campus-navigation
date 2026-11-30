"""Automated Verification Suite for Phase 21 — Immersive First-Person Realism,
Environmental Refinement & Visual Polish.
"""

from __future__ import annotations

import math
import os
import re
import subprocess
import tempfile
import unittest

from modules.campus_architecture import get_phase18_architecture_js, get_phase18_architecture_spec
from modules.campus_expansion import load_expanded_campus_map
from modules.first_person_navigation import (
    build_first_person_route_plan,
    get_first_person_hud_css,
    get_first_person_hud_html,
    get_first_person_threejs_code,
)
from modules.health import check_system_health
from modules.jain_digital_twin import (
    FLOOR_ELEVATIONS,
    build_jain_digital_twin_payload,
    get_jain_3d_route_data,
    render_jain_digital_twin_html,
)
from modules.route_finder import RouteFinder


class TestPhase21TrajectoryAndCorridorAlignment(unittest.TestCase):
    """Verify Phase 21 refined trajectories, FET corridor arc guard, elevator stages, and Canteen spacing."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.cmap = load_expanded_campus_map()
        cls.rf = RouteFinder(cls.cmap)

    def test_canteen_interior_stops_clearly_in_front_of_counter(self) -> None:
        route_data = get_jain_3d_route_data(self.cmap, self.rf, "OUT_GATE_MAIN", "OUT_DINING_COMPLEX", wheelchair_accessible=True)
        plan = build_first_person_route_plan(self.cmap, route_data, FLOOR_ELEVATIONS)
        self.assertTrue(plan["enabled"])
        by_tag = {p["zone_tag"]: p for p in plan["track_points"] if p.get("zone_tag")}
        self.assertIn("CANTEEN_PLAZA", by_tag)
        self.assertIn("CANTEEN_DOORS", by_tag)
        self.assertIn("CANTEEN_AISLE", by_tag)
        self.assertIn("CANTEEN_COUNTER_VIEW", by_tag)

        counter_pt = by_tag["CANTEEN_COUNTER_VIEW"]
        self.assertAlmostEqual(counter_pt["x"], 65.0, places=2)
        self.assertAlmostEqual(counter_pt["z"], 22.8, places=2)
        self.assertAlmostEqual(counter_pt["y"], FLOOR_ELEVATIONS[-1] + 0.34, places=2)
        # Ensure dining tables keep wheelchair turning space free on front vestibule bays (|x|=5.8, z=6.6)
        spec = get_phase18_architecture_spec(self.cmap)
        tables = spec.get("canteen", {}).get("dining_tables", [])
        self.assertEqual(len(tables), 10)
        self.assertFalse(any(abs(t["x"]) == 5.8 and t["z"] == 6.6 for t in tables))

    def test_fet_elevator_choreography_and_annular_corridor_arc(self) -> None:
        fet_route = get_jain_3d_route_data(self.cmap, self.rf, "OUT_GATE_MAIN", "FET_2F_CYBER_LAB", wheelchair_accessible=True)
        fet_plan = build_first_person_route_plan(self.cmap, fet_route, FLOOR_ELEVATIONS)
        self.assertTrue(fet_plan["enabled"])

        seg_kinds = [p["segment_kind"] for p in fet_plan["track_points"]]
        for expected in ["elev_approach", "elev_enter", "elev_cabin_board", "elevator", "elev_arrive_open", "elev_exit"]:
            self.assertIn(expected, seg_kinds, f"Missing Phase 21 elevator choreography stage: {expected}")

        tags = [p["zone_tag"] for p in fet_plan["track_points"]]
        self.assertIn("ELEV_LOBBY_APPROACH", tags)
        self.assertIn("ELEV_DOORS_ENTER", tags)
        self.assertIn("ELEV_CABIN_READY:0", tags)
        self.assertIn("ELEV_ARRIVED_OPEN:2", tags)
        self.assertIn("ELEV_EXIT_DOORS:2", tags)
        self.assertIn("FET_CORRIDOR_ARC", tags)

        # Verify indoor points sit cleanly at corridor surface elevation and clear of open atrium hole
        for pt in fet_plan["track_points"]:
            if pt["floor"] >= 0:
                self.assertAlmostEqual(pt["y"], FLOOR_ELEVATIONS[pt["floor"]] + 0.48, places=2)
            if pt["zone_tag"] == "FET_CORRIDOR_ARC":
                self.assertGreaterEqual(math.hypot(pt["x"], pt["z"]), 20.5)
            # Corridor-facing elevator entrance aligned at South face z=19.82
            if pt["segment_kind"] in ("elev_enter", "elev_exit"):
                self.assertAlmostEqual(pt["x"], -6.0, places=2)
                self.assertAlmostEqual(pt["z"], 19.82, places=2)


class TestPhase21VisualRealismCollisionAndHUD(unittest.TestCase):
    """Verify Phase 21 3D visual upgrades, slim FPP route, collision solver, HUD polish, and JS validity."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.cmap = load_expanded_campus_map()
        cls.rf = RouteFinder(cls.cmap)

    def test_architecture_canteen_chairs_and_fet_soffit_upgrades(self) -> None:
        arch_js = get_phase18_architecture_js()
        for tok in [
            "chairSeat",
            "chairBack",
            "chairFrame",
            "corridorSoffit",
            "backsplashTile",
            "elevatorLandingDoors",
            "ACCESS RAMP (1:14 UNVERIFIED)",
            "MENU BOARD (UNVERIFIED PLACEHOLDER)",
        ]:
            self.assertIn(tok, arch_js, f"Missing Phase 21 architectural token: {tok}")

    def test_digital_twin_slim_route_cabin_collision_and_hud_tokens(self) -> None:
        payload = build_jain_digital_twin_payload(
            self.cmap,
            self.rf,
            start_id="OUT_GATE_MAIN",
            dest_id="FET_2F_CYBER_LAB",
            wheelchair_accessible=True,
            fpp_config={"auto_enter_fpp": True, "initial_camera_mode": "first_person", "walkthrough_state": "READY_TO_WALK"},
        )
        html_out = render_jain_digital_twin_html(payload)

        for tok in [
            "routeOverviewTube",
            "routeFppLineMesh",
            "syncRouteAppearanceForMode",
            "updateElevCabDisplay",
            "updateElevatorDoorsAnimation",
            "cabDoorL",
            "cabDoorR",
            "elevPanelBoard",
            "initCollisionBoxes",
            "resolveFirstPersonCollision",
            "inferAreaLabel",
            "recalculateActiveRouteFromHud",
            "__FPP_CLEANUP",
            "accelRate:",
            "decelRate:",
            "headBobAmp:",
            "lastBlocked:",
            "fpp-area-name",
            "fpp-cam-readout",
            "fpp-progress-fill",
            "fpp-progress-pct",
            "fpp-collision-cue",
            "fpp-btn-recalc",
        ]:
            self.assertIn(tok, html_out, f"Missing Phase 21 digital twin/FPP token: {tok}")

        # Guard against TDZ crash: syncRouteAppearanceForMode is invoked before fppState declaration
        fn_start = html_out.find("function syncRouteAppearanceForMode()")
        self.assertNotEqual(fn_start, -1)
        fn_end = html_out.find("function rebuildRouteGeometry", fn_start)
        fn_body = html_out[fn_start:fn_end]
        self.assertNotIn("fppState", fn_body)
        self.assertIn("fpp-ui-immersive", fn_body)

        # Verify mobile touch D-pad sizing & HUD responsive rules
        css = get_first_person_hud_css()
        self.assertIn("40px", css)
        self.assertIn(".fpp-progress-fill", css)
        self.assertIn(".fpp-collision-cue", css)

        # Verify clean HTML/JS compilation via node --check
        scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html_out)
        self.assertTrue(scripts)
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
            tf.write(scripts[-1])
            tmp_js = tf.name
        try:
            proc = subprocess.run(["node", "--check", tmp_js], capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, proc.stderr)
        finally:
            os.unlink(tmp_js)

    def test_system_health_remains_healthy(self) -> None:
        health = check_system_health()
        self.assertEqual(health["status"], "HEALTHY")
        self.assertEqual(health["issues"], [])


if __name__ == "__main__":
    unittest.main()
