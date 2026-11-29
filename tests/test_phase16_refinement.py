"""Regression tests for Phase 16 final 3D architectural coherence, transitions, and mobile usability."""

import unittest

from modules.jain_digital_twin import (
    build_jain_digital_twin_payload,
    load_jain_campus_map,
    render_jain_digital_twin_html,
)
from modules.route_finder import RouteFinder


class TestPhase16DigitalTwinRefinement(unittest.TestCase):
    """Validate Phase 16 architectural alignment, route transitions, and responsive HUD wiring."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.campus_map = load_jain_campus_map()
        cls.route_finder = RouteFinder(cls.campus_map)

    def test_phase16_fit_camera_transition_hud_and_layer_toggles_present(self) -> None:
        """Rendered 3D scene must include Fit camera, floor transition callouts, and interactive legend toggles."""
        payload = build_jain_digital_twin_payload(
            campus_map=self.campus_map,
            route_finder=self.route_finder,
            start_id="OUT_GATE_MAIN",
            dest_id="FET_4F_HPC_CLUSTER",
            wheelchair_accessible=True,
            reduced_motion=False,
        )
        html = render_jain_digital_twin_html(payload)

        required = [
            "btn-cam-fit",
            "nav-transition-meta",
            "formatFloorShort",
            "isOutdoorToIndoor",
            "stairRailMat",
            "adaRailMat",
            "toggle-layer-stepfree",
            "toggle-layer-ramp",
            "toggle-layer-elevator",
            "toggle-layer-stairs",
            "toggle-layer-blocked",
            "legend-route",
            "layer-off",
            "p1.position.set(11.5, 4.1, 140)",
            "rampMesh.position.set(-18.0, 0.42, 24.0)",
        ]
        for token in required:
            self.assertIn(token, html, f"Missing Phase 16 token: {token}")

    def test_backend_source_of_truth_routes_dijkstra_and_bfs_cross_floor(self) -> None:
        """Verify Python RouteFinder computes valid cross-floor transitions for both Dijkstra and BFS."""
        for algo in ("dijkstra", "bfs"):
            payload = build_jain_digital_twin_payload(
                campus_map=self.campus_map,
                route_finder=self.route_finder,
                start_id="OUT_GATE_MAIN",
                dest_id="FET_4F_HPC_CLUSTER",
                algorithm=algo,
                wheelchair_accessible=True,
            )
            route = payload["active_route"]
            self.assertTrue(route["success"], f"{algo} route failed unexpectedly")
            self.assertGreaterEqual(len(route["cross_floor_transitions"]), 4)
            self.assertTrue(
                all(not step["has_stairs"] for step in route["steps"]),
                "Wheelchair route steps must not include stairs",
            )
            self.assertTrue(
                all(t["connector_type"] in ("Elevator", "Vertical Ramp") for t in route["cross_floor_transitions"]),
                "Wheelchair route floor changes must exclusively use Elevator or ADA Ramp",
            )
            self.assertGreaterEqual(
                sum(1 for t in route["cross_floor_transitions"] if t["connector_type"] == "Elevator"),
                4,
            )


if __name__ == "__main__":
    unittest.main()
