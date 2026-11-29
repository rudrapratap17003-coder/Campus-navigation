"""Automated Verification Tests for Phase 17 — Complete JAIN Global Campus Digital Twin."""

from __future__ import annotations

import json
import unittest

from modules.campus_expansion import (
    MAP_LAYER_CATALOG,
    compute_campus_expansion_stats,
    filter_locations_by_layers,
    get_building_details,
    get_campus_buildings,
    load_campus_expansion_bundle,
    load_expanded_campus_map,
    validate_coordinate_consistency,
)
from modules.campus_map import validate_campus_graph
from modules.destination_search import search_destinations
from modules.health import check_system_health
from modules.indoor_map import create_indoor_map_figure
from modules.jain_digital_twin import (
    build_jain_digital_twin_payload,
    load_jain_campus_map,
    render_jain_digital_twin_html,
)
from modules.route_finder import RouteFinder


class TestCampusExpansionDataModel(unittest.TestCase):
    """Verify modular Phase 17 spatial data integrity and zero baseline regression."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.expanded_cmap = load_expanded_campus_map(use_cache=False)
        cls.baseline_cmap = load_jain_campus_map(reload=True)
        cls.bundle = load_campus_expansion_bundle(use_cache=False)

    def test_baseline_79_node_dataset_preserved(self) -> None:
        self.assertEqual(len(self.baseline_cmap.locations), 79)
        self.assertEqual(len(self.baseline_cmap.connections), 106)

    def test_expanded_campus_bundle_and_counts(self) -> None:
        self.assertIn("config", self.bundle)
        self.assertIn("boundaries", self.bundle)
        self.assertIn("buildings", self.bundle)
        self.assertIn("facilities", self.bundle)
        self.assertIn("pathways", self.bundle)
        self.assertIn("entrances", self.bundle)
        self.assertIn("accessibility", self.bundle)
        self.assertIn("landmarks", self.bundle)

        stats = compute_campus_expansion_stats(self.expanded_cmap)
        self.assertEqual(stats["total_locations"], 88)
        self.assertEqual(stats["indoor_locations"], 67)
        self.assertEqual(stats["outdoor_locations"], 21)
        self.assertEqual(stats["total_pathways"], 130)
        self.assertEqual(stats["total_buildings"], 11)
        self.assertEqual(stats["indoor_navigable_buildings"], 1)
        self.assertEqual(stats["roads_count"], 7)

    def test_expanded_graph_validation_and_coordinate_sync(self) -> None:
        report = validate_campus_graph(self.expanded_cmap)
        self.assertTrue(report.is_valid, f"Graph invalid: {report.to_dict()}")
        self.assertEqual(report.connected_components, 1)
        self.assertEqual(report.wheelchair_connected_components, 1)
        self.assertEqual(len(report.invalid_edges), 0)
        self.assertEqual(len(report.duplicate_edges), 0)
        self.assertEqual(len(report.missing_floor_transitions), 0)

        sync = validate_coordinate_consistency(self.expanded_cmap)
        self.assertTrue(sync["is_consistent"], f"Transform mismatch: {sync['transform_errors']}")
        self.assertEqual(sync["checked_locations"], 88)

    def test_honesty_policy_no_unverified_fabrications(self) -> None:
        loc_ids = set(self.expanded_cmap.locations.keys())
        names_lower = [str(l.get("name", "")).lower() for l in self.expanded_cmap.get_all_locations()]
        for n in names_lower:
            self.assertNotIn("boys hostel", n)
            self.assertNotIn("girls hostel", n)
            self.assertNotIn("medical center", n)
            self.assertNotIn("bus bay", n)

        for expected_new_id in (
            "OUT_SPORTS_PLAZA",
            "OUT_NORTH_COURTS",
            "OUT_CENTRAL_LAWN",
            "OUT_GARDEN_PARK",
            "OUT_CAMPUS_POND",
            "OUT_FET_WEST_PARKING",
            "OUT_WEST_SUBSTATION",
            "OUT_EAST_ACADEMIC",
            "OUT_HOSTEL_NORTH_CLUSTER",
        ):
            self.assertIn(expected_new_id, loc_ids)
            loc = self.expanded_cmap.get_location(expected_new_id) or {}
            self.assertIn(loc.get("verification_status"), ("VERIFIED", "IMAGE_DERIVED", "APPROXIMATE"))


class TestCampusWideNavigationAndDirectory(unittest.TestCase):
    """Verify end-to-end campus-wide outdoor + indoor navigation and directory utilities."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.cmap = load_expanded_campus_map()
        cls.rf = RouteFinder(cls.cmap)

    def test_campus_wide_routes_resolve_cleanly(self) -> None:
        journeys = [
            ("OUT_GATE_MAIN", "FET_G_ENTRANCE_FOYER"),
            ("OUT_GATE_MAIN", "OUT_DINING_COMPLEX"),
            ("OUT_GATE_MAIN", "OUT_HOSTEL_BLOCKS"),
            ("OUT_GATE_MAIN", "OUT_SPORTS_PLAZA"),
            ("OUT_GATE_MAIN", "OUT_EAST_ACADEMIC"),
            ("OUT_HOSTEL_BLOCKS", "OUT_CRICKET_STADIUM"),
            ("FET_4F_HPC_CLUSTER", "OUT_SPORTS_PLAZA"),
            ("OUT_CAMPUS_POND", "OUT_HOSTEL_NORTH_CLUSTER"),
        ]
        for src, dst in journeys:
            res = self.rf.find_route(src, dst, algorithm="dijkstra", wheelchair_accessible=True)
            self.assertTrue(res.success, f"Wheelchair route failed for {src} -> {dst}: {res.error_message}")
            self.assertGreater(res.total_distance, 0.0)
            self.assertNotIn("OUT_FET_FRONT_PORTICO", res.path)

    def test_building_details_and_nearby_facilities(self) -> None:
        blds = get_campus_buildings(self.cmap)
        self.assertEqual(len(blds), 11)

        fet = get_building_details("BLD_FET", self.cmap)
        self.assertIsNotNone(fet)
        self.assertTrue(fet["indoor_navigation_supported"])
        self.assertEqual(fet["indoor_rooms_count"], 67)

        hostels = get_building_details("BLD_HOSTELS", self.cmap)
        self.assertIsNotNone(hostels)
        self.assertFalse(hostels["indoor_navigation_supported"])
        self.assertGreater(len(hostels["nearby_facilities"]), 0)

    def test_search_covers_expanded_facilities(self) -> None:
        for q, expected in (
            ("Playground", "OUT_SPORTS_PLAZA"),
            ("Hostels", "OUT_HOSTEL_BLOCKS"),
            ("Pond", "OUT_CAMPUS_POND"),
            ("East Academic", "OUT_EAST_ACADEMIC"),
            ("HPC", "FET_4F_HPC_CLUSTER"),
        ):
            hits = search_destinations(q, self.cmap, limit=10)
            self.assertTrue(any(h.location_id == expected for h in hits), f"Search '{q}' did not surface {expected}")


class Test2DAnd3DCampusRenderingAndHealth(unittest.TestCase):
    """Verify Phase 17 2D Plotly cartography, 3D Three.js digital twin HTML, and health checks."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.cmap = load_expanded_campus_map()
        cls.rf = RouteFinder(cls.cmap)

    def test_2d_map_north_up_orientation_and_layers(self) -> None:
        fig_outdoor = create_indoor_map_figure(
            self.cmap,
            floor_filter=-1,
            highlight_route=["OUT_GATE_MAIN", "OUT_GARDEN_PARK", "OUT_QUAD_CENTRAL", "OUT_DINING_COMPLEX", "OUT_SPORTS_PLAZA"],
            visible_layers=["all_campus"],
            highlighted_building_id="BLD_DINING",
        )
        y_range = list(fig_outdoor.layout.yaxis.range)
        self.assertGreater(y_range[0], y_range[1], "JAIN Outdoor 2D map Y axis must orient North UP (positive -> negative)")
        self.assertGreater(len(fig_outdoor.data), 10)

        for lid, _ in MAP_LAYER_CATALOG:
            if lid in ("roads", "pedestrian_pathways"):
                fig_l = create_indoor_map_figure(self.cmap, floor_filter=-1, visible_layers=[lid])
                self.assertIsNotNone(fig_l)
            else:
                matched = filter_locations_by_layers(self.cmap, [lid])
                self.assertGreater(len(matched), 0, f"Layer '{lid}' returned 0 nodes")
                fig_l = create_indoor_map_figure(self.cmap, floor_filter=-1, visible_layers=[lid])
                self.assertIsNotNone(fig_l)

    def test_3d_digital_twin_payload_and_fixed_buildings(self) -> None:
        payload = build_jain_digital_twin_payload(
            campus_map=self.cmap,
            route_finder=self.rf,
            start_id="OUT_GATE_MAIN",
            dest_id="OUT_HOSTEL_BLOCKS",
            wheelchair_accessible=True,
            selected_location_id="OUT_SPORTS_PLAZA",
            focus_target_id="BLD_HOSTELS",
        )
        self.assertEqual(len(payload["buildings"]), 11)
        self.assertEqual(len(payload["locations"]), 88)
        self.assertEqual(len(payload["pathways"]), 130)
        self.assertEqual(len(payload["roads"]), 7)
        self.assertTrue(payload["active_route"]["success"])

        html = render_jain_digital_twin_html(payload)
        for token in (
            "BLD_COLOSSEUM",
            "BLD_AQUATICS",
            "BLD_CRICKET",
            "BLD_DINING",
            "BLD_HOSTELS",
            "BLD_ADMIN",
            "BLD_EAST_ACADEMIC",
            "BLD_AEROSPACE",
            "BLD_HOSTEL_NORTH",
            "BLD_WEST_SUBSTATION",
            "btn-cam-overview",
            "btn-cam-hostel",
            "btn-cam-playground",
            "btn-cam-canteen",
            "btn-cam-selected",
            "showBuildingCard",
        ):
            self.assertIn(token, html, f"3D HTML missing expected Phase 17 token: {token}")

    def test_health_probe_preserves_baseline_and_reports_expanded(self) -> None:
        h = check_system_health()
        self.assertEqual(h["status"], "HEALTHY")
        sg = h["checks"]["spatial_graphs"]
        self.assertEqual(sg["jain_digital_twin"]["locations_count"], 79)
        self.assertEqual(sg["jain_digital_twin"]["pathways_count"], 106)
        self.assertEqual(sg["expanded_campus"]["locations_count"], 88)
        self.assertEqual(sg["expanded_campus"]["pathways_count"], 130)


if __name__ == "__main__":
    unittest.main()
