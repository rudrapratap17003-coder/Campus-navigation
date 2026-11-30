"""Automated Verification Suite for Master Phase — Complete Website Polish & UI/UX Optimization."""

from __future__ import annotations

import ast
from pathlib import Path
import re
import tempfile
import time
import unittest

from database.db_manager import DatabaseManager
from modules.campus_expansion import load_expanded_campus_map
from modules.health import check_system_health
from modules.obstacle_manager import ObstacleManager
from modules.ui_theme import (
    ACCENT_GREEN,
    CARD_BG,
    DESIGN_TOKENS,
    PRIMARY_BG,
    PRIMARY_GREEN,
    SECONDARY_BG,
    format_safe_error,
    render_badge,
    render_kpi_card,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestDesignTokensAndHelpers(unittest.TestCase):
    """Verify design system tokens, safe error formatting, and HTML rendering helpers."""

    def test_design_tokens_preserve_dark_green_brand_palette(self) -> None:
        colors = DESIGN_TOKENS["colors"]
        self.assertEqual(colors["bg_primary"], "#07130F")
        self.assertEqual(colors["bg_secondary"], "#0D1F18")
        self.assertEqual(colors["surface_card"], "#122820")
        self.assertEqual(colors["primary_green"], "#16A36A")
        self.assertEqual(colors["accent_green"], "#35D99A")
        self.assertEqual(PRIMARY_BG, colors["bg_primary"])
        self.assertEqual(SECONDARY_BG, colors["bg_secondary"])
        self.assertEqual(CARD_BG, colors["surface_card"])
        self.assertEqual(PRIMARY_GREEN, colors["primary_green"])
        self.assertEqual(ACCENT_GREEN, colors["accent_green"])
        for bp_key in ("mobile_sm", "tablet", "desktop", "wide"):
            self.assertIn(bp_key, DESIGN_TOKENS["breakpoints"])

    def test_format_safe_error_hides_internal_details_and_preserves_safe_validation(self) -> None:
        safe_val = format_safe_error(ValueError("Please select two distinct locations."))
        self.assertEqual(safe_val, "Please select two distinct locations.")

        for leaky_exc in (
            RuntimeError("sqlite3.OperationalError: no such table at C:\\Users\\admin\\campus.db"),
            ValueError("Traceback (most recent call last): SELECT * FROM users"),
            OSError("/users/local/secrets failed"),
        ):
            masked = format_safe_error(leaky_exc, "Fallback safe guidance.")
            self.assertEqual(masked, "Fallback safe guidance.")
            self.assertNotIn("sqlite", masked.lower())
            self.assertNotIn("traceback", masked.lower())
            self.assertNotIn("c:\\", masked.lower())

    def test_render_kpi_card_and_badge_structure(self) -> None:
        card_html = render_kpi_card("Remaining Distance", "42.5 m", "Total: 100.0 m", border_accent="#16A36A")
        self.assertIn("ui-card", card_html)
        self.assertIn("border-top: 3px solid #16A36A;", card_html)
        self.assertIn("42.5 m", card_html)

        badge_html = render_badge("<script>alert(1)</script>", "info")
        self.assertNotIn("<script>", badge_html)
        self.assertIn("&lt;script&gt;", badge_html)


class TestPageStaticAndBugFixes(unittest.TestCase):
    """Verify AST validity and resolved UI/Python bugs across entrypoint and all 10 pages."""

    def test_all_pages_and_main_parse_cleanly(self) -> None:
        targets = [REPO_ROOT / "main.py", *sorted((REPO_ROOT / "pages").glob("*.py"))]
        self.assertGreaterEqual(len(targets), 11)
        for path in targets:
            source = path.read_text(encoding="utf-8")
            ast.parse(source, filename=str(path))

    def test_live_navigation_does_not_discard_render_kpi_card_calls(self) -> None:
        live_nav_src = (REPO_ROOT / "pages" / "live_navigation.py").read_text(encoding="utf-8")
        tree = ast.parse(live_nav_src)
        discarded_calls = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                func = node.value.func
                if isinstance(func, ast.Name) and func.id == "render_kpi_card":
                    discarded_calls.append(node.lineno)
        self.assertEqual(
            discarded_calls,
            [],
            f"render_kpi_card() return value discarded without st.markdown at line(s): {discarded_calls}",
        )

    def test_3d_campus_map_initializes_nav_session_before_load_route_and_updates_counts(self) -> None:
        src = (REPO_ROOT / "pages" / "3d_campus_map.py").read_text(encoding="utf-8")
        init_pos = src.find('st.session_state["nav_session"] = NavigationSession()')
        use_pos = src.find("nav_session.start_preview(")
        self.assertNotEqual(init_pos, -1)
        self.assertNotEqual(use_pos, -1)
        self.assertLess(init_pos, use_pos, "nav_session must be initialized before Saved Routes 'Load Route' calls it.")
        self.assertNotIn("Search 79 campus locations", src)
        self.assertNotIn("79 locations and 106 pathways", src)
        self.assertIn("db_manager.save_place(current_user, dest_id, safe_place_name)", src)
        self.assertNotIn('st.session_state["3d_matched_dest_select"] = p_loc', src)

    def test_campus_map_floor_filter_container_wraps_controls_and_counts_match(self) -> None:
        map_src = (REPO_ROOT / "pages" / "campus_map.py").read_text(encoding="utf-8")
        self.assertRegex(
            map_src,
            re.compile(r'st\.markdown\("##### 🏢 Building Floor Filter"\)\s*\n\s{8}if is_jain:'),
        )
        obs_src = (REPO_ROOT / "pages" / "obstacle_reports.py").read_text(encoding="utf-8")
        self.assertNotIn("79 Locations", obs_src)

    def test_main_guest_navigation_places_overview_first(self) -> None:
        main_src = (REPO_ROOT / "main.py").read_text(encoding="utf-8")
        guest_block = main_src.split("else:")[-1]
        overview_pos = guest_block.find('"Overview"')
        account_pos = guest_block.find('"Account"')
        self.assertNotEqual(overview_pos, -1)
        self.assertNotEqual(account_pos, -1)
        self.assertLess(overview_pos, account_pos)


class TestCachingPerformanceAndIsolatedRBAC(unittest.TestCase):
    """Verify fast cached campus loading and strict isolated DB RBAC enforcement."""

    def test_cached_expanded_map_load_is_fast_and_isolated(self) -> None:
        first = load_expanded_campus_map()
        t0 = time.perf_counter()
        second = load_expanded_campus_map()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertIsNot(first, second)
        self.assertEqual(len(first.get_all_locations()), 88)
        self.assertEqual(first.graph.number_of_edges(), 130)
        self.assertEqual(len(second.get_all_locations()), 88)
        self.assertEqual(second.graph.number_of_edges(), 130)
        self.assertLess(elapsed_ms, 1500.0)

    def test_isolated_rbac_role_permissions_and_health(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test_polish_rbac.db"
            db = DatabaseManager(db_path=str(db_path))
            cmap = load_expanded_campus_map()
            obs = ObstacleManager(db_manager=db, campus_map=cmap)

            admin = db.create_user("Admin User", "polish_admin", "StrongPass1!", role="Administrator", account_status="Active")
            staff = db.create_user("Staff User", "polish_staff", "StrongPass1!", role="Field Staff", account_status="Active", actor_user=admin)
            student = db.create_user("Student User", "polish_student", "StrongPass1!", role="Student", account_status="Active")

            report = obs.submit_report(
                obstacle_category="Blocked pathway",
                severity="High",
                description="Temporary ladder across corridor",
                location_id="OUT_GATE_MAIN",
                reporter_name="Student User",
            )
            with self.assertRaises(PermissionError):
                obs.verify_report(report["report_id"], actor_user=student)
            with self.assertRaises(PermissionError):
                db.update_user_role(student["user_id"], "Administrator", actor_user=staff)

            obs.verify_report(report["report_id"], actor_user=staff)
            obs.resolve_report(report["report_id"], resolution_notes="Ladder cleared.", actor_user=admin)
            logs = db.get_audit_logs(limit=20)
            self.assertGreaterEqual(len(logs), 2)

        health = check_system_health()
        self.assertEqual(health["status"], "HEALTHY")
