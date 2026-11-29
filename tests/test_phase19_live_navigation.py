"""Comprehensive Automated Verification Suite for Phase 19 Live Positioning & Navigation."""

from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import unittest

from database.db_manager import DatabaseManager
from modules.campus_expansion import load_expanded_campus_map
from modules.health import check_system_health
from modules.indoor_map import create_indoor_map_figure
from modules.jain_digital_twin import build_jain_digital_twin_payload, render_jain_digital_twin_html
from modules.navigation_guidance import UNVERIFIED_AUDIT_NODES, build_phase19_guidance
from modules.obstacle_manager import ObstacleManager
from modules.position_tracking import (
    CampusGeoreference,
    GPS_ACTIVE,
    GPS_LOW_ACCURACY,
    GPS_SIGNAL_LOST,
    LOCATION_UNAVAILABLE,
    MANUAL_POSITION,
    PERMISSION_DENIED,
    PositionFix,
    PositionTrackerState,
    QR_CHECKPOINT_CONFIRMED,
    SIMULATED_TEST_GPS,
    apply_gps_jitter_filter,
    create_test_simulation_georeference,
    evaluate_position_on_route,
    format_accuracy_honest,
    sanitize_fix_for_log,
    validate_gps_reading,
)
from modules.qr_checkpoints import (
    load_campus_checkpoints,
    render_printable_checkpoint_card,
    render_qr_png_bytes,
    render_qr_svg,
    resolve_qr_payload,
    sign_qr_token,
    validate_checkpoints_against_map,
    verify_qr_token_signature,
)
from modules.route_finder import RouteFinder
from modules.route_recalculation import (
    DEVIATION_DETECTED,
    NEW_ROUTE_READY,
    NO_ALTERNATIVE_ROUTE,
    POSITION_NEEDS_CONFIRMATION,
    ROUTE_ACTIVE,
    RouteRecalculationEngine,
    find_mode_aware_route,
)


class TestPhase19Positioning(unittest.TestCase):
    """Verify honest GPS handling, calibration gating, jitter filtering, QR hold, and privacy."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.cmap = load_expanded_campus_map()

    def test_accuracy_formatting_honest(self) -> None:
        self.assertEqual(format_accuracy_honest(20.4), "±20 m reported")
        self.assertEqual(format_accuracy_honest(4.6), "±4.6 m reported")
        self.assertEqual(format_accuracy_honest(None), "Accuracy unknown")

    def test_gps_validation_states_and_uncalibrated_honesty(self) -> None:
        now = 1_700_000_000.0
        uncal = CampusGeoreference()
        self.assertFalse(uncal.is_calibrated)
        with self.assertRaises(ValueError):
            uncal.latlon_to_campus(12.641, 77.441)

        fix_good = validate_gps_reading(12.641, 77.441, 14.0, timestamp_s=now - 2.0, now_s=now, georeference=uncal)
        self.assertEqual(fix_good.status, GPS_ACTIVE)
        self.assertIsNone(fix_good.campus_x)
        self.assertIn("uncalibrated", fix_good.disclosure_label.lower())

        fix_low = validate_gps_reading(12.641, 77.441, 42.0, timestamp_s=now - 1.0, now_s=now, georeference=uncal)
        self.assertEqual(fix_low.status, GPS_LOW_ACCURACY)

        fix_stale = validate_gps_reading(12.641, 77.441, 10.0, timestamp_s=now - 120.0, now_s=now, georeference=uncal)
        self.assertEqual(fix_stale.status, GPS_SIGNAL_LOST)

        fix_bad = validate_gps_reading("NaN", 77.441, 10.0, timestamp_s=now, now_s=now)
        self.assertEqual(fix_bad.status, LOCATION_UNAVAILABLE)

    def test_simulated_georeference_round_trip_and_mandatory_tagging(self) -> None:
        sim_geo = create_test_simulation_georeference()
        self.assertTrue(sim_geo.is_calibrated)
        self.assertTrue(sim_geo.is_test_simulation)
        lat, lon = sim_geo.campus_to_latlon(20.0, 140.0)
        cx, cz = sim_geo.latlon_to_campus(lat, lon)
        self.assertAlmostEqual(cx, 20.0, places=1)
        self.assertAlmostEqual(cz, 140.0, places=1)

        sim_fix = validate_gps_reading(lat, lon, 12.0, georeference=sim_geo)
        self.assertEqual(sim_fix.status, SIMULATED_TEST_GPS)
        self.assertTrue(sim_fix.is_simulated)
        self.assertIn("SIMULATED TEST GPS", sim_fix.disclosure_label)

    def test_jitter_filter_and_privacy_log_redaction(self) -> None:
        p1 = PositionFix(
            status=GPS_ACTIVE,
            source_type="gps",
            campus_x=20.0,
            campus_z=140.0,
            floor=-1,
            latitude=12.641234,
            longitude=77.441567,
            accuracy_m=10.0,
            confidence="HIGH",
            timestamp_s=100.0,
            is_live_tracking=True,
        )
        spike = PositionFix(
            status=GPS_LOW_ACCURACY,
            source_type="gps",
            campus_x=180.0,
            campus_z=10.0,
            floor=-1,
            latitude=12.649999,
            longitude=77.449999,
            accuracy_m=22.0,
            confidence="MODERATE",
            timestamp_s=101.0,
            is_live_tracking=True,
        )
        filtered = apply_gps_jitter_filter(p1, spike)
        self.assertEqual(filtered.campus_x, 20.0)
        self.assertEqual(filtered.campus_z, 140.0)

        safe_log = sanitize_fix_for_log(p1)
        self.assertNotIn("12.641234", safe_log)
        self.assertNotIn("77.441567", safe_log)
        self.assertIn("pos_status=GPS ACTIVE", safe_log)

    def test_qr_hold_blocks_stale_gps_override_and_manual_fallback(self) -> None:
        tracker = PositionTrackerState()
        cps = load_campus_checkpoints()
        res = resolve_qr_payload("ACN1:JAIN-FET-0F-LOBBY", self.cmap, checkpoints=cps)
        qr_fix = tracker.update_from_qr(res, now_s=2000.0)
        self.assertEqual(qr_fix.status, QR_CHECKPOINT_CONFIRMED)
        self.assertEqual(qr_fix.matched_location_id, "FET_G_ENTRANCE_FOYER")
        self.assertFalse(qr_fix.is_live_tracking)

        stale_gps = PositionFix(
            status=GPS_ACTIVE,
            source_type="gps",
            campus_x=20.0,
            campus_z=140.0,
            floor=-1,
            accuracy_m=12.0,
            confidence="HIGH",
            timestamp_s=1995.0,
            is_live_tracking=True,
        )
        accepted, _reason = tracker.update_from_gps(stale_gps)
        self.assertFalse(accepted)
        self.assertEqual(tracker.active_fix.matched_location_id, "FET_G_ENTRANCE_FOYER")

        man_fix = tracker.update_from_manual("OUT_GATE_MAIN", self.cmap, now_s=2010.0)
        self.assertEqual(man_fix.status, MANUAL_POSITION)
        self.assertFalse(man_fix.is_live_tracking)
        self.assertIn("MANUAL POSITION", man_fix.disclosure_label)

        tracker.gps_permission_state = "granted"
        tracker.stop_gps_tracking()
        self.assertEqual(tracker.gps_permission_state, "stopped")


class TestPhase19QRCheckpoints(unittest.TestCase):
    """Verify QR checkpoint integrity, encoder, printable card, HMAC, and spoof rejection."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.cmap = load_expanded_campus_map()
        cls.checkpoints = load_campus_checkpoints()

    def test_checkpoint_dataset_strictly_valid_and_proposed_flag(self) -> None:
        validation = validate_checkpoints_against_map(self.cmap)
        self.assertTrue(validation["valid"], f"Checkpoint errors: {validation['errors']}")
        self.assertEqual(validation["count"], 12)
        for cp in self.checkpoints:
            self.assertEqual(cp.get("installation_status"), "PROPOSED_NOT_INSTALLED")

    def test_qr_encoder_png_svg_and_card_generation(self) -> None:
        tok = "ACN1:JAIN-FET-0F-LOBBY"
        png_bytes = render_qr_png_bytes(tok, scale=6, quiet_zone=4)
        self.assertTrue(png_bytes.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertGreater(len(png_bytes), 400)

        svg_str = render_qr_svg(tok)
        self.assertIn("<svg", svg_str)
        self.assertIn("<rect", svg_str)

        card_html = render_printable_checkpoint_card(self.checkpoints[0])
        self.assertIn("PROPOSED_NOT_INSTALLED", card_html)
        self.assertIn("data:image/svg+xml;base64,", card_html)

    def test_qr_spoof_rejection_and_optional_env_hmac(self) -> None:
        bad_url = resolve_qr_payload("https://evil.example.com/inject", self.cmap, self.checkpoints)
        self.assertFalse(bad_url["valid"])
        bad_tok = resolve_qr_payload("UNKNOWN_FAKE_TOKEN", self.cmap, self.checkpoints)
        self.assertFalse(bad_tok["valid"])

        prev_env = os.environ.get("CAMPUS_QR_SIGNING_KEY")
        try:
            os.environ["CAMPUS_QR_SIGNING_KEY"] = "unit-test-ephemeral-secret"
            signed = sign_qr_token("ACN1:JAIN-FET-0F-LOBBY")
            self.assertIn("|", signed)
            res_ok = resolve_qr_payload(signed, self.cmap, self.checkpoints)
            self.assertTrue(res_ok["valid"])

            tampered = signed[:-4] + "0000"
            sig_ok, _base = verify_qr_token_signature(tampered)
            self.assertFalse(sig_ok)
            res_tamper = resolve_qr_payload(tampered, self.cmap, self.checkpoints)
            self.assertFalse(res_tamper["valid"])
        finally:
            if prev_env is None:
                os.environ.pop("CAMPUS_QR_SIGNING_KEY", None)
            else:
                os.environ["CAMPUS_QR_SIGNING_KEY"] = prev_env


class TestPhase19GuidanceAndRerouting(unittest.TestCase):
    """Verify accessible route modes, Canteen audit disclosures, progress, and detour rerouting."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.cmap = load_expanded_campus_map()
        cls.rf = RouteFinder(cls.cmap)

    def test_guidance_generation_elevator_entrance_and_canteen_advisory(self) -> None:
        route = self.rf.find_route("OUT_GATE_MAIN", "FET_2F_CYBER_LAB", wheelchair_accessible=True)
        self.assertTrue(route.success)
        steps = build_phase19_guidance(route.path, self.cmap)
        self.assertGreaterEqual(len(steps), 3)
        self.assertTrue(any(s.has_elevator for s in steps))
        self.assertEqual(steps[-1].action_type, "arrive")
        self.assertTrue(all(bool(s.voice_text.strip()) for s in steps))

        canteen_bundle = find_mode_aware_route(
            self.cmap, self.rf, "OUT_GATE_MAIN", "OUT_DINING_COMPLEX", route_mode="wheelchair"
        )
        self.assertTrue(canteen_bundle["route"].success)
        self.assertTrue(canteen_bundle["contains_unverified_segments"])
        self.assertTrue(any("not yet been physically accessibility-audited" in w.lower() for w in canteen_bundle["warnings"]))

        strict_bundle = find_mode_aware_route(
            self.cmap, self.rf, "OUT_GATE_MAIN", "OUT_DINING_COMPLEX", route_mode="shortest_verified_accessible"
        )
        self.assertFalse(strict_bundle["route"].success)
        self.assertEqual(build_phase19_guidance(["OUT_GATE_MAIN"], self.cmap), [])

    def test_route_progress_and_uncertainty_gates(self) -> None:
        route = self.rf.find_route("OUT_GATE_MAIN", "FET_2F_CYBER_LAB", wheelchair_accessible=True)
        loc_mid = self.cmap.get_location(route.path[1])
        fix_mid = PositionFix(
            status=GPS_ACTIVE,
            source_type="gps",
            campus_x=float(loc_mid["x"]),
            campus_z=float(loc_mid["y"]),
            floor=int(loc_mid["floor"]),
            accuracy_m=10.0,
            confidence="HIGH",
            is_live_tracking=True,
        )
        prog_a = evaluate_position_on_route(fix_mid, route.path, self.cmap)
        self.assertIn(prog_a["match_state"], ("ON_ROUTE", "NEAR_WAYPOINT"))
        self.assertGreater(prog_a["progress_pct"], 0.0)

        # Low-confidence fix off-route must request confirmation instead of silent rerouting
        engine = RouteRecalculationEngine()
        noisy_fix = PositionFix(
            status=GPS_LOW_ACCURACY,
            source_type="gps",
            campus_x=120.0,
            campus_z=-120.0,
            floor=-1,
            accuracy_m=62.0,
            confidence="LOW",
            is_live_tracking=True,
        )
        outcome_hold = engine.evaluate_and_reroute(
            self.cmap, self.rf, list(route.path), "FET_2F_CYBER_LAB", noisy_fix, now_s=1000.0
        )
        self.assertEqual(outcome_hold.state, POSITION_NEEDS_CONFIRMATION)
        self.assertFalse(outcome_hold.rerouted)

    def test_off_route_hysteresis_cooldown_and_obstacle_detour(self) -> None:
        route = self.rf.find_route("OUT_GATE_MAIN", "FET_G_ENTRANCE_FOYER", wheelchair_accessible=True)
        self.assertTrue(route.success)
        engine = RouteRecalculationEngine(cooldown_seconds=20.0, consecutive_off_route_threshold=2)

        off_fix = PositionFix(
            status=GPS_ACTIVE,
            source_type="gps",
            campus_x=110.0,
            campus_z=85.0,
            floor=-1,
            accuracy_m=6.0,
            confidence="HIGH",
            is_live_tracking=True,
        )
        first = engine.evaluate_and_reroute(self.cmap, self.rf, list(route.path), "FET_G_ENTRANCE_FOYER", off_fix, now_s=100.0)
        self.assertEqual(first.state, DEVIATION_DETECTED)
        self.assertFalse(first.rerouted)

        second = engine.evaluate_and_reroute(self.cmap, self.rf, list(route.path), "FET_G_ENTRANCE_FOYER", off_fix, now_s=102.0)
        self.assertEqual(second.state, NEW_ROUTE_READY)
        self.assertTrue(second.rerouted)

        # Anti-loop cooldown should prevent instant oscillation right after reroute
        third = engine.evaluate_and_reroute(self.cmap, self.rf, list(route.path), "FET_G_ENTRANCE_FOYER", off_fix, now_s=105.0)
        self.assertFalse(third.rerouted)
        self.assertEqual(third.state, DEVIATION_DETECTED)

        # Verified obstacle blocking current route edge triggers immediate detour cleanly in isolated temp DB
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "phase19_obs_test.db"
            db = DatabaseManager(db_path=str(db_path))
            local_cmap = load_expanded_campus_map(use_cache=False)
            obs_mgr = ObstacleManager(db_manager=db, campus_map=local_cmap)
            local_rf = RouteFinder(local_cmap)
            base_route = local_rf.find_route("OUT_GATE_MAIN", "FET_G_ENTRANCE_FOYER", wheelchair_accessible=True)
            self.assertGreaterEqual(len(base_route.path), 3)
            blk_u, blk_v = base_route.path[0], base_route.path[1]

            rep = obs_mgr.submit_report(
                obstacle_category="Blocked pathway",
                severity="High",
                description="Temporary Phase 19 test barricade",
                source_location_id=blk_u,
                destination_location_id=blk_v,
                reporter_name="Phase19Test",
            )
            obs_mgr.update_report_status(rep["report_id"], "Verified", resolution_notes="Confirmed block")
            obs_mgr.sync_obstacles_to_campus_map(local_cmap)

            detour = engine.evaluate_and_reroute(
                local_cmap,
                local_rf,
                list(base_route.path),
                "FET_G_ENTRANCE_FOYER",
                fix=None,
                route_mode="wheelchair",
                obstacle_manager=obs_mgr,
                now_s=106.0,
            )
            self.assertIn(detour.state, (NEW_ROUTE_READY, NO_ALTERNATIVE_ROUTE))
            if detour.rerouted:
                self.assertNotIn((blk_u, blk_v), list(zip(detour.route_result.path, detour.route_result.path[1:])))
            db.close()

    def test_no_timer_drift_and_destination_change_reroute(self) -> None:
        route = self.rf.find_route("OUT_GATE_MAIN", "FET_2F_CYBER_LAB", wheelchair_accessible=True)
        loc_mid = self.cmap.get_location(route.path[1])
        fix_old = PositionFix(
            status=GPS_ACTIVE,
            source_type="gps",
            campus_x=float(loc_mid["x"]),
            campus_z=float(loc_mid["y"]),
            floor=int(loc_mid["floor"]),
            accuracy_m=8.0,
            confidence="HIGH",
            timestamp_s=100.0,
            is_live_tracking=True,
        )
        p1 = evaluate_position_on_route(fix_old, route.path, self.cmap)
        # Same coordinates evaluated later without new movement must yield identical progress
        p2 = evaluate_position_on_route(fix_old, route.path, self.cmap)
        self.assertEqual(p1["progress_pct"], p2["progress_pct"])
        self.assertEqual(p1["completed_distance_m"], p2["completed_distance_m"])

        engine = RouteRecalculationEngine()
        chg = engine.evaluate_and_reroute(
            self.cmap,
            self.rf,
            list(route.path),
            "FET_G_ENTRANCE_FOYER",
            fix_old,
            destination_changed=True,
            now_s=200.0,
        )
        self.assertTrue(chg.rerouted)
        self.assertEqual(chg.state, NEW_ROUTE_READY)
        self.assertEqual(chg.route_result.path[-1], "FET_G_ENTRANCE_FOYER")

        bad = engine.evaluate_and_reroute(
            self.cmap,
            self.rf,
            list(route.path),
            "NON_EXISTENT_NODE",
            fix_old,
            destination_changed=True,
            now_s=210.0,
        )
        self.assertEqual(bad.state, NO_ALTERNATIVE_ROUTE)
        self.assertFalse(bad.rerouted)

    def test_route_modes_and_no_unprompted_sensor_autostart(self) -> None:
        for mode_name in ("standard", "wheelchair", "step_free", "shortest_verified_accessible"):
            res = find_mode_aware_route(
                self.cmap, self.rf, "OUT_GATE_MAIN", "FET_2F_CYBER_LAB", route_mode=mode_name
            )
            self.assertTrue(res["route"].success, f"Mode {mode_name} should resolve FET Cyber Lab cleanly")

        bridge_html = Path("modules/components/live_sensor_bridge/index.html").read_text(encoding="utf-8")
        # Ensure geolocation / camera calls occur inside explicit click listeners only
        self.assertIn('btnStartGps.addEventListener("click"', bridge_html)
        self.assertIn('btnScanQr.addEventListener("click"', bridge_html)
        self.assertIn("voiceEnabled = false", bridge_html)


class TestPhase19VisualSyncAndSecurity(unittest.TestCase):
    """Verify 2D/3D synchronization payloads, syntax of bridge JS, and system health."""

    def test_2d_and_3d_live_overlays_and_bridge_js_security(self) -> None:
        cmap = load_expanded_campus_map()
        rf = RouteFinder(cmap)
        route = rf.find_route("OUT_GATE_MAIN", "FET_2F_CYBER_LAB", wheelchair_accessible=True)
        self.assertTrue(route.success)
        sim_geo = create_test_simulation_georeference()
        lat, lon = sim_geo.campus_to_latlon(20.0, 140.0)
        sim_fix = validate_gps_reading(lat, lon, 14.0, georeference=sim_geo, is_simulated=True)

        live_state = {
            "active": True,
            "completed_idx": 2,
            "next_waypoint_id": route.path[2],
            "reroute_state": ROUTE_ACTIVE,
            "fix": sim_fix.to_public_dict(),
        }

        fig = create_indoor_map_figure(cmap, floor_filter=None, highlight_route=route.path, live_nav_state=live_state)
        trace_names = {t.name for t in fig.data if t.name}
        self.assertIn("Completed Route", trace_names)
        self.assertIn("Remaining Route", trace_names)
        self.assertIn("Next Waypoint", trace_names)
        self.assertIn("Live User Position", trace_names)

        payload = build_jain_digital_twin_payload(
            cmap, rf, start_id="OUT_GATE_MAIN", dest_id="FET_2F_CYBER_LAB", live_nav_state=live_state
        )
        self.assertTrue(payload["config"]["has_live_navigation"])
        self.assertIn("y_elev", payload["live_navigation"]["fix"])
        html_out = render_jain_digital_twin_html(payload)
        self.assertIn("btn-cam-follow-user", html_out)
        self.assertIn("liveUserBeaconGroup", html_out)

        # Bridge JS syntax + explicit-permission enforcement
        bridge_html = Path("modules/components/live_sensor_bridge/index.html").read_text(encoding="utf-8")
        scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", bridge_html)
        self.assertTrue(scripts)
        self.assertIn("clearWatch", bridge_html)
        self.assertIn("t.stop()", bridge_html)
        self.assertIn('btnStartGps.addEventListener("click"', bridge_html)

        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
            tf.write(scripts[-1])
            tmp_js = tf.name
        try:
            proc = subprocess.run(["node", "--check", tmp_js], capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, proc.stderr)
        finally:
            os.unlink(tmp_js)

        health = check_system_health()
        self.assertEqual(health["status"], "HEALTHY")
        self.assertEqual(health["issues"], [])


if __name__ == "__main__":
    unittest.main()
