"""Regression tests for Phase 15 Advanced 3D Campus Digital Twin enhancements."""

import json
import unittest
from pathlib import Path

from modules.jain_digital_twin import (
    build_jain_digital_twin_payload,
    load_jain_campus_map,
    render_jain_digital_twin_html,
)
from modules.route_finder import RouteFinder


class TestPhase15DigitalTwinEnhancements(unittest.TestCase):
    """Validate Phase 15 architectural, HUD, camera, route, and accessibility upgrades."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.campus_map = load_jain_campus_map()
        cls.route_finder = RouteFinder(cls.campus_map)

    def test_reduced_motion_config_propagation(self) -> None:
        """Payload must serialize reduced_motion config boolean accurately."""
        payload_on = build_jain_digital_twin_payload(
            campus_map=self.campus_map,
            route_finder=self.route_finder,
            start_id="OUT_GATE_MAIN",
            dest_id="FET_4F_HPC_CLUSTER",
            wheelchair_accessible=True,
            reduced_motion=True,
        )
        payload_off = build_jain_digital_twin_payload(
            campus_map=self.campus_map,
            route_finder=self.route_finder,
            reduced_motion=False,
        )

        self.assertIs(payload_on["config"]["reduced_motion"], True)
        self.assertIs(payload_off["config"]["reduced_motion"], False)
        json_str = json.dumps(payload_on, ensure_ascii=False)
        self.assertGreater(len(json_str), 5000)

    def test_rendered_html_contains_phase15_controls_and_architecture(self) -> None:
        """Rendered HTML must include architectural meshes, cutaway, camera presets, and route HUD controls."""
        payload = build_jain_digital_twin_payload(
            campus_map=self.campus_map,
            route_finder=self.route_finder,
            start_id="OUT_GATE_MAIN",
            dest_id="FET_4F_HPC_CLUSTER",
            wheelchair_accessible=True,
            reduced_motion=False,
        )
        html = render_jain_digital_twin_html(payload)

        required_tokens = [
            "btn-cam-iso",
            "btn-cam-overview",
            "btn-cam-top",
            "btn-cam-front",
            "btn-cam-side",
            "btn-cam-rotate",
            "btn-cam-reset",
            "btn-fl-exploded",
            "explode-gap-slider",
            "explode-gap-val",
            "btn-view-cutaway",
            "nav-btn-speed",
            "nav-btn-follow",
            "btn-card-origin",
            "btn-card-dest",
            "card-verif",
            "createFloorTagSprite",
            "createCorridorRingGeometry",
            "upperSlabMat",
            "wallPartitionMat",
            "rebuildRouteGeometry",
            "targetFloorY",
            "selectionHaloGroup",
            "getFramedCamPos",
        ]
        for token in required_tokens:
            self.assertIn(token, html, f"Missing Phase 15 contract token: {token}")

        # Verify empty/no-route payload renders cleanly without f-string format issues
        empty_payload = build_jain_digital_twin_payload(
            campus_map=self.campus_map,
            route_finder=self.route_finder,
            reduced_motion=True,
        )
        empty_html = render_jain_digital_twin_html(empty_payload)
        self.assertIn("<!DOCTYPE html>", empty_html)
        self.assertIn("three.min.js", empty_html)

    def test_page_wiring_and_responsive_stacking_rule(self) -> None:
        """3D map page must wire reduced_motion and responsive stacking below 1100px."""
        page_path = Path(__file__).resolve().parent.parent / "pages" / "3d_campus_map.py"
        src = page_path.read_text(encoding="utf-8")
        self.assertIn("reduced_motion=pref_reduced_motion", src)
        self.assertIn("@media (max-width: 1100px)", src)
        self.assertIn("[data-testid=\"stHorizontalBlock\"]:has(iframe)", src)


if __name__ == "__main__":
    unittest.main()
