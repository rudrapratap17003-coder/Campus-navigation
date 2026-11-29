"""Automated Verification Suite for Immersive First-Person 3D Campus Navigation."""

from __future__ import annotations

import math
import os
import re
import subprocess
import tempfile
import unittest

from modules.campus_expansion import load_expanded_campus_map
from modules.first_person_navigation import (
    DEFAULT_EYE_HEIGHT_M,
    DEFAULT_FPP_FOV_DEG,
    DEFAULT_WALK_SPEED_MPS,
    build_first_person_route_plan,
    compute_yaw_radians,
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
from modules.navigation_session import NavigationSession, NavigationState
from modules.obstacle_manager import ObstacleManager
from modules.route_finder import RouteFinder
from database.db_manager import DatabaseManager


class TestFirstPersonTrajectoryAndThresholds(unittest.TestCase):
    """Verify FPP trajectory calculation, headings, elevations, doorways, and invalid routes."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.cmap = load_expanded_campus_map()
        cls.rf = RouteFinder(cls.cmap)

    def test_fpp_camera_and_walk_defaults(self) -> None:
        self.assertGreaterEqual(DEFAULT_EYE_HEIGHT_M, 1.65)
        self.assertLessEqual(DEFAULT_EYE_HEIGHT_M, 1.75)
        self.assertGreaterEqual(DEFAULT_FPP_FOV_DEG, 70)
        self.assertLessEqual(DEFAULT_FPP_FOV_DEG, 80)
        self.assertGreater(DEFAULT_WALK_SPEED_MPS, 0.8)

    def test_cardinal_yaw_orientation_threejs_axes(self) -> None:
        # Three.js forward looks down -Z; moving North (-Z) => yaw = 0
        self.assertAlmostEqual(compute_yaw_radians((0.0, 10.0), (0.0, 0.0)), 0.0, places=4)
        # Moving East (+X) => yaw = -pi/2
        self.assertAlmostEqual(compute_yaw_radians((0.0, 0.0), (10.0, 0.0)), -math.pi / 2.0, places=3)
        # Moving West (-X) => yaw = +pi/2
        self.assertAlmostEqual(compute_yaw_radians((0.0, 0.0), (-10.0, 0.0)), math.pi / 2.0, places=3)

    def test_main_gate_to_canteen_entrance_and_interior_plan(self) -> None:
        route_data = get_jain_3d_route_data(self.cmap, self.rf, "OUT_GATE_MAIN", "OUT_DINING_COMPLEX", wheelchair_accessible=True)
        plan = build_first_person_route_plan(
            self.cmap,
            route_data,
            FLOOR_ELEVATIONS,
            auto_enter_fpp=True,
            initial_camera_mode="first_person",
            walkthrough_state="READY_TO_WALK",
        )
        self.assertTrue(plan["enabled"])
        self.assertTrue(plan["auto_enter_fpp"])
        self.assertEqual(plan["initial_camera_mode"], "first_person")
        self.assertEqual(plan["position_mode"], "SIMULATED_WALKTHROUGH")
        self.assertTrue(plan["contains_unverified_segments"])
        self.assertFalse(plan["is_exterior_only_dest"])

        tags = [p["zone_tag"] for p in plan["track_points"]]
        self.assertIn("CANTEEN_PLAZA", tags)
        self.assertIn("CANTEEN_DOORS", tags)
        self.assertIn("CANTEEN_AISLE", tags)
        self.assertIn("CANTEEN_COUNTER_VIEW", tags)
        # Cumulative distances monotonically increase
        dists = [p["cum_dist_m"] for p in plan["track_points"]]
        self.assertEqual(dists, sorted(dists))
        self.assertGreater(plan["total_track_distance_m"], 100.0)

    def test_fet_multi_floor_elevator_and_exterior_building_isolation(self) -> None:
        fet_route = get_jain_3d_route_data(self.cmap, self.rf, "OUT_GATE_MAIN", "FET_2F_CYBER_LAB", wheelchair_accessible=True)
        fet_plan = build_first_person_route_plan(self.cmap, fet_route, FLOOR_ELEVATIONS, auto_enter_fpp=True, initial_camera_mode="first_person")
        self.assertTrue(fet_plan["enabled"])
        floors = {p["floor"] for p in fet_plan["track_points"]}
        self.assertIn(-1, floors)
        self.assertIn(0, floors)
        self.assertIn(1, floors)
        self.assertIn(2, floors)
        self.assertIn("elevator", [p["segment_kind"] for p in fet_plan["track_points"]])

        # Non-wheelchair FET route includes staircase vertical segments
        stair_route = get_jain_3d_route_data(self.cmap, self.rf, "FET_0F_STAIRS_WEST", "FET_2F_STAIRS_WEST", wheelchair_accessible=False)
        stair_plan = build_first_person_route_plan(self.cmap, stair_route, FLOOR_ELEVATIONS)
        self.assertTrue(stair_plan["enabled"])
        self.assertIn("stairs", [p["segment_kind"] for p in stair_plan["track_points"]])

        hostel_route = get_jain_3d_route_data(self.cmap, self.rf, "OUT_GATE_MAIN", "OUT_HOSTEL_BLOCKS", wheelchair_accessible=True)
        hostel_plan = build_first_person_route_plan(self.cmap, hostel_route, FLOOR_ELEVATIONS)
        self.assertTrue(hostel_plan["is_exterior_only_dest"])
        # Must bypass Canteen plaza instead of cutting through interior dining hall
        tags = [p["zone_tag"] for p in hostel_plan["track_points"]]
        self.assertIn("CANTEEN_PLAZA_BYPASS", tags)
        self.assertNotIn("CANTEEN_AISLE", tags)

    def test_invalid_or_obstacle_blocked_routes(self) -> None:
        bad_plan = build_first_person_route_plan(self.cmap, {"success": False, "path": [], "waypoints": []})
        self.assertFalse(bad_plan["enabled"])
        self.assertEqual(bad_plan["track_points"], [])

        same_plan = build_first_person_route_plan(self.cmap, get_jain_3d_route_data(self.cmap, self.rf, "OUT_GATE_MAIN", "OUT_GATE_MAIN"))
        self.assertFalse(same_plan["enabled"])

        # Verified obstacle blocking primary West Ramp edge causes detour cleanly
        with tempfile.TemporaryDirectory() as tmp:
            db = DatabaseManager(db_path=os.path.join(tmp, "fpp_obs.db"))
            local_cmap = load_expanded_campus_map(use_cache=False)
            obs = ObstacleManager(db_manager=db, campus_map=local_cmap)
            rep = obs.submit_report(
                obstacle_category="Blocked pathway",
                severity="Critical",
                description="Temp Gate-Park block",
                source_location_id="OUT_GATE_MAIN",
                destination_location_id="OUT_GARDEN_PARK",
                reporter_name="FppTest",
            )
            obs.update_report_status(rep["report_id"], "Verified", resolution_notes="Active block")
            obs.sync_obstacles_to_campus_map(local_cmap)
            local_rf = RouteFinder(local_cmap)
            detour_payload = build_jain_digital_twin_payload(
                local_cmap, local_rf, obs, start_id="OUT_GATE_MAIN", dest_id="OUT_DINING_COMPLEX", wheelchair_accessible=True
            )
            self.assertTrue(detour_payload["first_person_navigation"]["enabled"])
            self.assertNotIn("OUT_GARDEN_PARK", detour_payload["active_route"]["path"])
            db.close()


class TestFirstPersonThreeJsControllerAndHUD(unittest.TestCase):
    """Verify rendered Three.js controller symbols, camera modes, positioning separation, and JS validity."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.cmap = load_expanded_campus_map()
        cls.rf = RouteFinder(cls.cmap)

    def test_payload_and_threejs_api_completeness(self) -> None:
        live_fix = {
            "active": True,
            "completed_idx": 1,
            "fix": {
                "campus_x": 20.0,
                "campus_z": 140.0,
                "floor": -1,
                "source_type": "gps",
                "is_simulated": False,
                "accuracy_m": 12.0,
            },
        }
        payload = build_jain_digital_twin_payload(
            self.cmap,
            self.rf,
            start_id="OUT_GATE_MAIN",
            dest_id="OUT_DINING_COMPLEX",
            wheelchair_accessible=True,
            live_nav_state=live_fix,
            fpp_config={
                "auto_enter_fpp": True,
                "initial_camera_mode": "first_person",
                "walkthrough_state": "READY_TO_WALK",
                "position_mode": "LIVE_POSITIONING",
            },
        )
        self.assertTrue(payload["config"]["has_first_person_nav"])
        self.assertEqual(payload["first_person_navigation"]["position_mode"], "LIVE_POSITIONING")

        html_out = render_jain_digital_twin_html(payload)
        required_tokens = [
            "enableFirstPersonMode",
            "disableFirstPersonMode",
            "setFirstPersonPosition",
            "updateFirstPersonCamera",
            "followNavigator",
            "setFirstPersonDirection",
            "resetFirstPersonCamera",
            "createHumanNavigatorModel",
            "updateNavigatorWalkCycle",
            "__CAMPUS_FPP_CONTROLLER",
            "seekRouteFraction",
            "seekRouteDistance",
            "SIMULATED WALKTHROUGH — NOT LIVE POSITIONING",
            "LIVE GPS / QR POSITIONING",
            "EXTERIOR APPROACH ONLY",
            "YOU HAVE ARRIVED",
            "Return to Campus Overview",
            "fpp-touch-fwd",
            "btn-cam-fpp",
            "btn-cam-tpp",
            "disposeSceneResources",
        ]
        for tok in required_tokens:
            self.assertIn(tok, html_out, f"Missing expected FPP token: {tok}")

        qr_fix = {
            "active": True,
            "completed_idx": 2,
            "fix": {
                "campus_x": -6.0,
                "campus_z": 18.0,
                "floor": 0,
                "source_type": "qr_checkpoint",
                "is_simulated": False,
                "accuracy_m": 1.0,
            },
        }
        qr_payload = build_jain_digital_twin_payload(
            self.cmap,
            self.rf,
            start_id="OUT_GATE_MAIN",
            dest_id="FET_2F_CYBER_LAB",
            wheelchair_accessible=True,
            live_nav_state=qr_fix,
            fpp_config={"auto_enter_fpp": True, "initial_camera_mode": "first_person", "position_mode": "LIVE_POSITIONING"},
        )
        self.assertEqual(qr_payload["first_person_navigation"]["position_mode"], "LIVE_POSITIONING")

        for tok in ["cancelAnimationFrame", "shutdownTwinResources", "LOW CONFIDENCE", "LIVE QR CHECKPOINT ANCHORED"]:
            self.assertIn(tok, html_out, f"Missing lifecycle/live token: {tok}")

        # Validate complete embedded Three.js script syntax via Node.js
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

    def test_hud_and_health_checks(self) -> None:
        self.assertIn("fpp-nav-hud", get_first_person_hud_css())
        self.assertIn("fpp-btn-walk", get_first_person_hud_html())
        self.assertIn("isReducedMotion", get_first_person_threejs_code())
        # Guard against regression on NavigationSession.route attribute used by START CALCULATING
        sess = NavigationSession()
        ok = sess.start_preview("OUT_GATE_MAIN", "OUT_DINING_COMPLEX", self.cmap, self.rf, algorithm="dijkstra", wheelchair_mode=True)
        self.assertTrue(ok)
        self.assertEqual(sess.state, NavigationState.ROUTE_PREVIEW)
        self.assertIsNotNone(sess.route)
        self.assertTrue(sess.route.success)
        health = check_system_health()
        self.assertEqual(health["status"], "HEALTHY")
        self.assertEqual(health["issues"], [])


if __name__ == "__main__":
    unittest.main()
