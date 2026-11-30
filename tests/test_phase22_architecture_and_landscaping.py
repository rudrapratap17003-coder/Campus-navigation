"""Phase 22 verification suite: Realistic campus architecture, glass facades, landscaping, roads, and 2D/3D sync."""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
import unittest

from modules.campus_architecture import get_phase18_architecture_js, get_phase18_architecture_spec
from modules.campus_expansion import (
    load_baseline_jain_map,
    load_campus_expansion_bundle,
    load_expanded_campus_map,
)
from modules.first_person_navigation import get_first_person_threejs_code
from modules.health import check_system_health
from modules.indoor_map import create_indoor_map_figure
from modules.jain_digital_twin import build_jain_digital_twin_payload, render_jain_digital_twin_html
from modules.route_finder import RouteFinder
from modules.three_d_map import build_3d_scene_payload, render_three_d_scene_html


class TestPhase22ArchitectureAndLandscaping(unittest.TestCase):
    """Validate Phase 22 glass materials, building palettes, trees, roads, 2D sync, and syntax."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.baseline_map = load_baseline_jain_map()
        cls.expanded_map = load_expanded_campus_map()
        cls.bundle = load_campus_expansion_bundle(use_cache=False)
        cls.route_finder = RouteFinder(cls.expanded_map)
        cls.arch_js = get_phase18_architecture_js()
        cls.arch_spec = get_phase18_architecture_spec(cls.expanded_map)

        route = cls.route_finder.find_shortest_distance("OUT_GATE_MAIN", "FET_GF_LOBBY")
        cls.twin_payload = build_jain_digital_twin_payload(
            cls.expanded_map,
            route_finder=cls.route_finder,
            start_id="OUT_GATE_MAIN",
            dest_id="FET_GF_LOBBY",
        )
        cls.twin_html = render_jain_digital_twin_html(cls.twin_payload)
        cls.simple_3d_payload = build_3d_scene_payload(
            cls.expanded_map,
            route_finder=cls.route_finder,
            start_id="OUT_GATE_MAIN",
            dest_id="FET_GF_LOBBY",
        )
        cls.simple_3d_html = render_three_d_scene_html(cls.simple_3d_payload)
        cls.sample_route = route

    def test_campus_topology_and_asset_counts_preserved(self) -> None:
        """All baseline & expanded node, pathway, building, and road counts remain untouched."""
        self.assertEqual(self.baseline_map.graph.number_of_nodes(), 79)
        self.assertEqual(self.baseline_map.graph.number_of_edges(), 106)
        self.assertEqual(self.expanded_map.graph.number_of_nodes(), 88)
        self.assertEqual(self.expanded_map.graph.number_of_edges(), 130)
        self.assertEqual(len(self.bundle["buildings"].get("buildings", [])), 11)
        self.assertGreaterEqual(len(self.bundle["pathways"].get("roads", [])), 7)
        self.assertEqual(len(self.arch_spec["lighting_presets"]), 3)

    def test_three_reflective_glass_variants_and_environment(self) -> None:
        """Blue, neutral-grey, and green-tinted reflective glass materials are wired with procedural sky envMap."""
        for token in (
            "createProceduralSkyEnvTexture",
            "proceduralEnvTex",
            "windowGlassBlue",
            "windowGlassNeutral",
            "windowGlassGreen",
            "doorGlass",
            "resolveGlassVariant",
            "clearcoat: 1.0",
            "envMap: proceduralEnvTex",
            "scene.environment = proceduralEnvTex",
        ):
            self.assertIn(token, self.arch_js, f"Missing glass/reflection token: {token}")
        self.assertIn("scene.environment = proceduralEnvTex", self.twin_html)

    def test_building_typology_color_palettes_present(self) -> None:
        """Academic, Hostel, Canteen, and Accessible infrastructure materials exist with tasteful contrast."""
        for token in (
            "canteenWall",
            "canteenTrimSage",
            "canteenTimber",
            "academicBlue",
            "hostelOchre",
            "terracotta",
            "parkingAdaBlue",
            "MENU BOARD (UNVERIFIED PLACEHOLDER)",
        ):
            self.assertIn(token, self.arch_js, f"Missing architectural palette token: {token}")

    def test_road_hierarchy_footpaths_and_three_tree_archetypes(self) -> None:
        """Main vs secondary roads, raised footpaths, quad plaza, and 3 distinct tree archetypes are generated cleanly."""
        for token in (
            "roadMainMat",
            "roadSecondaryMat",
            "footpathMat",
            "quadPlaza",
            "sidewalkMesh",
            "broadCandidates",
            "cypressCandidates",
            "plazaCandidates",
            "spawnTreeArchetype",
        ):
            self.assertIn(token, self.twin_html, f"Missing outdoor/roadway token: {token}")
        self.assertIn("isClearForLandscaping", self.arch_js)
        self.assertIn("shrubLeaf", self.arch_js)
        self.assertIn("shrubLight", self.arch_js)

    def test_2d_campus_map_sync_renders_roads_and_canopies(self) -> None:
        """2D Plotly campus overview preserves graph routing while showing differentiated roads and clear canopies."""
        fig = create_indoor_map_figure(
            self.expanded_map,
            floor_filter=-1,
            highlight_route=self.sample_route.path,
        )
        trace_names = [t.name for t in fig.data if t.name]
        self.assertIn("Campus Roadways", trace_names)
        self.assertIn("Parkland Tree Canopies", trace_names)
        canopy_trace = next(t for t in fig.data if t.name == "Parkland Tree Canopies")
        self.assertGreater(len(canopy_trace.x), 0)

    def test_all_embedded_js_and_modules_pass_node_syntax_check(self) -> None:
        """Every generated Three.js / JS bundle compiles with zero JavaScript syntax errors under Node.js."""
        bundles = {
            "phase18_architecture": self.arch_js,
            "phase20_fpp": get_first_person_threejs_code(),
            "jain_digital_twin_inline": "\n".join(
                re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", self.twin_html, flags=re.S)
            ),
            "three_d_map_inline": "\n".join(
                re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", self.simple_3d_html, flags=re.S)
            ),
        }
        for name, js_src in bundles.items():
            self.assertGreater(len(js_src), 1000, f"Unexpectedly small JS payload for {name}")
            fd, temp_path = tempfile.mkstemp(suffix=".js")
            os.close(fd)
            try:
                with open(temp_path, "w", encoding="utf-8") as fh:
                    fh.write(js_src)
                proc = subprocess.run(["node", "--check", temp_path], capture_output=True, text=True, check=False)
                self.assertEqual(proc.returncode, 0, f"node --check failed for {name}:\n{proc.stderr}")
            finally:
                if os.path.exists(temp_path):
                    os.remove(temp_path)

    def test_system_health_remains_healthy(self) -> None:
        """Application health diagnostics pass with HEALTHY status and empty issue list."""
        report = check_system_health()
        self.assertEqual(report.get("status"), "HEALTHY")
        self.assertEqual(report.get("issues"), [])


if __name__ == "__main__":
    unittest.main()
