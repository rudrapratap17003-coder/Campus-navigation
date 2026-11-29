"""Phase 18 Automated Verification Suite: Realistic 3D Campus Architecture, Canteen Interior,
Two-Way 2D/3D Synchronization, Lighting/Performance & Intelligent Campus Navigation.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database.db_manager import DatabaseManager
from modules.accessibility import AccessibilityEngine
from modules.campus_architecture import get_phase18_architecture_js, get_phase18_architecture_spec
from modules.campus_expansion import (
    find_matching_dropdown_label,
    load_baseline_jain_map,
    load_campus_expansion_bundle,
    load_expanded_campus_map,
    resolve_sync_target_ids,
    validate_coordinate_consistency,
)
from modules.health import check_system_health
from modules.jain_digital_twin import build_jain_digital_twin_payload, render_jain_digital_twin_html
from modules.obstacle_manager import ObstacleManager
from modules.route_finder import RouteFinder


class TestPhase18RealisticCampus(unittest.TestCase):
    """Comprehensive verification for Phase 18 realistic digital twin & navigation."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.baseline_map = load_baseline_jain_map()
        cls.expanded_map = load_expanded_campus_map()
        cls.bundle = load_campus_expansion_bundle(use_cache=False)
        cls.route_finder = RouteFinder(cls.expanded_map)
        cls.acc_engine = AccessibilityEngine(cls.expanded_map)

    def test_baseline_and_expanded_graph_counts_preserved(self) -> None:
        """Preserve baseline 79/106 and expanded 88/130 graph integrity."""
        self.assertEqual(len(self.baseline_map.locations), 79)
        self.assertEqual(len(self.baseline_map.connections), 106)
        self.assertEqual(len(self.expanded_map.locations), 88)
        self.assertEqual(len(self.expanded_map.connections), 130)
        consistency = validate_coordinate_consistency(self.expanded_map)
        self.assertTrue(consistency["is_consistent"], f"Consistency errors: {consistency['transform_errors']}")

    def test_canteen_and_fet_honest_architectural_metadata(self) -> None:
        """Verify BLD_DINING, ENT_DINING, and ACC_DINING_RAMP disclose unverified field audits."""
        buildings = {b["id"]: b for b in self.bundle["buildings"]["buildings"]}
        self.assertEqual(len(buildings), 11)
        self.assertIn("BLD_FET", buildings)
        self.assertIn("BLD_DINING", buildings)

        dining = buildings["BLD_DINING"]
        p18_dining = dining["phase18_architecture"]
        self.assertFalse(p18_dining["interior_layout"]["contains_unverified_brands"])
        self.assertEqual(
            p18_dining["interior_layout"]["menu_board_label"],
            "MENU BOARD (UNVERIFIED PLACEHOLDER)",
        )
        self.assertIn("APPROXIMATE", p18_dining["interior_layout"]["interior_verification"])
        self.assertIn("UNVERIFIED", p18_dining["accessibility_status"]["ramp_verification"])

        entrances = {e["id"]: e for e in self.bundle["entrances"]["entrances"]}
        self.assertIn("UNVERIFIED", entrances["ENT_DINING"]["physical_audit_status"])

        acc_features = {a["id"]: a for a in self.bundle["accessibility"]["accessibility_features"]}
        self.assertEqual(acc_features["ACC_DINING_RAMP"]["verification_status"], "UNVERIFIED")

    def test_phase18_architecture_spec_structure(self) -> None:
        """Validate corridor-aligned FET door specs, canteen seating aisles, lighting presets & bounds."""
        spec = get_phase18_architecture_spec(self.expanded_map)
        self.assertEqual(spec["schema_version"], "phase18.1")

        fet_doors = spec["fet"]["room_doors"]
        self.assertGreaterEqual(len(fet_doors), 25)
        for d in fet_doors:
            self.assertIn(d["floor"], (0, 1, 2, 3, 4))
            # Corridor annular ring is ~18-20.5m; doors sit at r >= 20.8m away from center
            radial = (d["door_x"] ** 2 + d["door_z"] ** 2) ** 0.5
            self.assertGreaterEqual(radial, 20.5, f"Door {d['id']} overlaps central courtyard!")

        canteen = spec["canteen"]
        self.assertEqual(len(canteen["dining_tables"]), 10)
        # Preserve central aisle >= 2.2m (tables keep |x| >= 5.0m)
        for tbl in canteen["dining_tables"]:
            self.assertGreaterEqual(abs(tbl["x"]), 5.0)
        self.assertEqual(canteen["interior_verification"], "APPROXIMATE")
        self.assertEqual(canteen["accessibility_verification"], "UNVERIFIED")

        for preset in ("morning", "afternoon", "evening"):
            self.assertIn(preset, spec["lighting_presets"])
        self.assertGreaterEqual(spec["camera_bounds"]["min_y"], 2.0)

    def test_3d_html_builders_and_js_syntax_valid(self) -> None:
        """Render 3D digital twin HTML with Phase 18 builders and verify zero JS syntax errors via node."""
        payload = build_jain_digital_twin_payload(
            campus_map=self.expanded_map,
            route_finder=self.route_finder,
            start_id="OUT_GATE_MAIN",
            dest_id="OUT_DINING_COMPLEX",
            algorithm="dijkstra",
            wheelchair_accessible=True,
            selected_location_id="OUT_DINING_COMPLEX",
            focus_target_id="BLD_DINING",
            explicit_focus=True,
        )
        self.assertIn("architecture", payload)
        self.assertTrue(payload["config"]["explicit_focus"])

        html = render_jain_digital_twin_html(payload)
        for token in (
            "createDoorGroup",
            "createWindowBay",
            "createSignboardMesh",
            "enhanceFetArchitecture",
            "buildCanteenComplex",
            "enhanceSecondaryBuildings",
            "buildCampusEnvironmentInfra",
            "applyLightingPreset",
            "clampCameraBounds",
            "disposeSceneResources",
            "window.SCENE_PERF_METRICS",
            "btn-cam-canteen-interior",
            "btn-cam-canteen-dining",
            "btn-cam-canteen-counter",
            "btn-canteen-cutaway",
            "btn-doors-toggle",
            "btn-light-morning",
            "btn-light-evening",
            "MENU BOARD (UNVERIFIED PLACEHOLDER)",
            "InstancedMesh",
        ):
            self.assertIn(token, html, f"Missing Phase 18 token in 3D HTML: {token}")

        scripts = re.findall(r"<script[^>]*>(.*?)</script>", html, re.S)
        js_code = "\n".join(s for s in scripts if s.strip())
        fd, temp_path = tempfile.mkstemp(suffix=".js")
        try:
            os.write(fd, js_code.encode("utf-8"))
            os.close(fd)
            proc = subprocess.run(["node", "--check", temp_path], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, f"node --check failed:\n{proc.stderr}")
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_required_campus_journeys_dijkstra_bfs_and_wheelchair(self) -> None:
        """Validate all 10 required campus journeys with Dijkstra, BFS, and wheelchair constraints."""
        journeys = [
            ("OUT_GATE_MAIN", "FET_G_ENTRANCE_FOYER"),
            ("OUT_GATE_MAIN", "OUT_HOSTEL_BLOCKS"),
            ("OUT_GATE_MAIN", "OUT_DINING_COMPLEX"),
            ("FET_G_ENTRANCE_FOYER", "OUT_DINING_COMPLEX"),
            ("FET_G_ENTRANCE_FOYER", "OUT_SPORTS_PLAZA"),
            ("FET_G_ENTRANCE_FOYER", "OUT_PARKING_ACC"),
            ("OUT_HOSTEL_BLOCKS", "OUT_DINING_COMPLEX"),
            ("OUT_HOSTEL_BLOCKS", "OUT_SPORTS_PLAZA"),
            ("OUT_PARKING_ACC", "FET_G_ENTRANCE_FOYER"),
            ("OUT_DINING_COMPLEX", "OUT_GATE_MAIN"),
        ]
        for src, dst in journeys:
            dijk_wc = self.route_finder.find_route(src, dst, algorithm="dijkstra", wheelchair_accessible=True)
            bfs_wc = self.route_finder.find_route(src, dst, algorithm="bfs", wheelchair_accessible=True)
            self.assertTrue(dijk_wc.success, f"Dijkstra wheelchair failed for {src}->{dst}: {dijk_wc.error_message}")
            self.assertTrue(bfs_wc.success, f"BFS wheelchair failed for {src}->{dst}: {bfs_wc.error_message}")
            self.assertEqual(dijk_wc.path[0], src)
            self.assertEqual(dijk_wc.path[-1], dst)
            self.assertGreater(dijk_wc.total_distance, 0.0)
            self.assertGreater(len(dijk_wc.steps), 0)
            self.assertFalse(any(s.has_stairs for s in dijk_wc.steps), f"Stairs used in wheelchair route {src}->{dst}")

        # Verify multi-floor indoor-outdoor journey uses elevator, never stairs
        hpc_route = self.route_finder.find_route(
            "OUT_GATE_MAIN", "FET_4F_HPC_CLUSTER", algorithm="dijkstra", wheelchair_accessible=True
        )
        self.assertTrue(hpc_route.success)
        self.assertTrue(any(s.has_elevator for s in hpc_route.steps))
        self.assertFalse(any(s.has_stairs for s in hpc_route.steps))

    def test_dynamic_obstacle_detour_around_canteen(self) -> None:
        """Blocking OUT_QUAD_CENTRAL <-> OUT_DINING_COMPLEX forces an obstacle-aware detour."""
        working_map = load_expanded_campus_map(use_cache=False)
        with tempfile.TemporaryDirectory() as tmpdir:
            db_mgr = DatabaseManager(db_path=Path(tmpdir) / "phase18_test_obs.db")
            obs_mgr = ObstacleManager(db_manager=db_mgr, campus_map=working_map)
            obs_mgr.register_campus_map(working_map)

            rf = RouteFinder(working_map)
            base_res = rf.find_route("FET_G_ENTRANCE_FOYER", "OUT_DINING_COMPLEX", algorithm="dijkstra", wheelchair_accessible=True)
            self.assertTrue(base_res.success)

            rep = obs_mgr.submit_report(
                obstacle_category="Construction work",
                severity="High",
                description="Phase 18 test blockage",
                source_location_id="OUT_QUAD_CENTRAL",
                destination_location_id="OUT_DINING_COMPLEX",
                reporter_name="test_user",
            )
            obs_mgr.update_report_status(rep["report_id"], "Verified", "Verified in Phase 18 test")

            working_map2 = load_expanded_campus_map(use_cache=False)
            obs_mgr.sync_obstacles_to_campus_map(working_map2)
            rf2 = RouteFinder(working_map2)
            detour_res = rf2.find_route("FET_G_ENTRANCE_FOYER", "OUT_DINING_COMPLEX", algorithm="dijkstra", wheelchair_accessible=True)
            self.assertTrue(detour_res.success)
            pairs = list(zip(detour_res.path, detour_res.path[1:]))
            self.assertNotIn(("OUT_QUAD_CENTRAL", "OUT_DINING_COMPLEX"), pairs)
            self.assertNotIn(("OUT_DINING_COMPLEX", "OUT_QUAD_CENTRAL"), pairs)

    def test_two_way_id_sync_resolution_helpers(self) -> None:
        """Building and node IDs resolve bi-directionally across Explorer, 2D Map, and 3D Map."""
        res_canteen = resolve_sync_target_ids("BLD_DINING", self.expanded_map)
        self.assertEqual(res_canteen["building_id"], "BLD_DINING")
        self.assertEqual(res_canteen["location_id"], "OUT_DINING_COMPLEX")

        res_hpc = resolve_sync_target_ids("FET_4F_HPC_CLUSTER", self.expanded_map)
        self.assertEqual(res_hpc["building_id"], "BLD_FET")
        self.assertEqual(res_hpc["location_id"], "FET_4F_HPC_CLUSTER")

        labels = [
            "[Outdoor] SBMJCE Dining Complex & Cafeteria (OUT_DINING_COMPLEX)",
            "[Floor 4] HPC Supercomputing Cluster (FET_4F_HPC_CLUSTER)",
        ]
        self.assertEqual(
            find_matching_dropdown_label(res_canteen["location_id"], labels),
            labels[0],
        )
        self.assertEqual(
            find_matching_dropdown_label(res_hpc["location_id"], labels),
            labels[1],
        )

    def test_application_health_clean(self) -> None:
        """System health check passes with zero critical issues after Phase 18 updates."""
        health = check_system_health()
        self.assertEqual(health["status"], "HEALTHY")
        self.assertEqual(health["issues"], [])


if __name__ == "__main__":
    unittest.main()
