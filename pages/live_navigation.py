"""Live Campus Positioning, Turn-by-Turn Navigation & Intelligent Route Guidance (Phase 19)."""

from __future__ import annotations

import html as html_lib
import time
from typing import Any, Dict, List, Optional, Tuple

import streamlit as st

from modules.campus_expansion import load_expanded_campus_map
from modules.campus_map import CampusMap
from modules.destination_search import search_destinations
from modules.indoor_map import create_indoor_map_figure
from modules.live_browser_bridges import render_live_sensor_bridge
from modules.navigation_guidance import GuidanceStep, build_phase19_guidance
from modules.navigation_instructions import format_floor_name
from modules.position_tracking import (
    CampusGeoreference,
    GPS_CONNECTING,
    GPS_LOW_ACCURACY,
    GPS_SIGNAL_LOST,
    LOCATION_UNAVAILABLE,
    MANUAL_POSITION,
    PERMISSION_DENIED,
    PositionFix,
    PositionTrackerState,
    QR_CHECKPOINT_CONFIRMED,
    SIMULATED_TEST_GPS,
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
    resolve_qr_payload,
    sign_qr_token,
)
from modules.route_finder import RouteFinder
from modules.route_recalculation import (
    DEVIATION_DETECTED,
    NEW_ROUTE_READY,
    NO_ALTERNATIVE_ROUTE,
    POSITION_NEEDS_CONFIRMATION,
    ROUTE_ACTIVE,
    ROUTE_MODES,
    RecalculationOutcome,
    RouteRecalculationEngine,
    find_mode_aware_route,
)
from modules.ui_theme import (
    ACCENT_GREEN,
    INFO,
    PRIMARY_GREEN,
    WARNING,
    apply_custom_theme,
    get_app_services,
    render_breadcrumbs,
    render_kpi_card,
    render_section_header,
)

apply_custom_theme()

st.markdown(
    """
    <style>
    .p19-status-pill {
        display: inline-block;
        padding: 5px 12px;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 800;
        letter-spacing: 0.45px;
        margin-right: 8px;
    }
    .p19-card {
        background: rgba(18, 40, 32, 0.94);
        border: 1px solid rgba(53, 217, 154, 0.30);
        border-radius: 14px;
        padding: 16px 18px;
        margin-bottom: 12px;
    }
    .p19-step-active {
        background: linear-gradient(135deg, rgba(16, 185, 129, 0.22), rgba(14, 165, 233, 0.16));
        border: 2px solid #35D99A;
        border-radius: 14px;
        padding: 18px 20px;
        margin: 8px 0 12px 0;
    }
    .p19-progress-track {
        width: 100%;
        height: 11px;
        border-radius: 999px;
        background: rgba(255, 255, 255, 0.10);
        overflow: hidden;
        margin: 8px 0 4px 0;
    }
    .p19-progress-fill {
        height: 100%;
        background: linear-gradient(90deg, #10B981, #38BDF8);
        border-radius: 999px;
        transition: width 0.25s ease;
    }
    @media (max-width: 768px) {
        div[data-testid="stHorizontalBlock"] {
            flex-direction: column !important;
        }
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
            width: 100% !important;
            flex: 1 1 100% !important;
        }
        .stButton > button {
            min-height: 44px !important;
            font-size: 0.95rem !important;
        }
        .p19-step-active {
            padding: 14px 14px !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _format_loc_label(loc: Dict[str, Any]) -> str:
    fl = int(loc.get("floor", -1))
    fl_str = "Outdoor" if fl == -1 else ("0F Ground" if fl == 0 else f"{fl}F")
    return f"{loc.get('name', loc['id'])} · [{fl_str}] ({loc['id']})"


def _init_phase19_state(cmap: CampusMap, valid_ids: List[str]) -> None:
    """Initialize all Phase 19 live positioning and navigation state cleanly."""
    if "phase19_tracker" not in st.session_state:
        st.session_state["phase19_tracker"] = PositionTrackerState()
    if "phase19_georef" not in st.session_state:
        st.session_state["phase19_georef"] = CampusGeoreference()
    if "phase19_reroute_engine" not in st.session_state:
        st.session_state["phase19_reroute_engine"] = RouteRecalculationEngine()
    if "phase19_nav_state" not in st.session_state:
        st.session_state["phase19_nav_state"] = "IDLE"  # IDLE | ACTIVE | PAUSED | ARRIVED
    if "phase19_route_mode" not in st.session_state:
        st.session_state["phase19_route_mode"] = "wheelchair"
    if "phase19_last_nonce" not in st.session_state:
        st.session_state["phase19_last_nonce"] = -1
    if "phase19_step_idx" not in st.session_state:
        st.session_state["phase19_step_idx"] = 0
    if "phase19_qr_feedback" not in st.session_state:
        st.session_state["phase19_qr_feedback"] = None
    if "phase19_last_outcome" not in st.session_state:
        st.session_state["phase19_last_outcome"] = None
    if "phase19_sim_obstacle_obs_id" not in st.session_state:
        st.session_state["phase19_sim_obstacle_obs_id"] = None

    default_src = "OUT_GATE_MAIN" if "OUT_GATE_MAIN" in valid_ids else valid_ids[0]
    default_dst = "FET_2F_CONCOURSE" if "FET_2F_CONCOURSE" in valid_ids else valid_ids[min(1, len(valid_ids) - 1)]

    shared = st.session_state.get("shared_route_spec") or {}
    prefill_dest = st.session_state.pop("phase19_prefill_dest", None)

    if "phase19_source_id" not in st.session_state:
        s_init = shared.get("start_id", default_src)
        st.session_state["phase19_source_id"] = s_init if s_init in valid_ids else default_src
    if "phase19_dest_id" not in st.session_state:
        d_init = shared.get("dest_id", default_dst)
        st.session_state["phase19_dest_id"] = d_init if d_init in valid_ids else default_dst
    if prefill_dest and prefill_dest in valid_ids:
        st.session_state["phase19_dest_id"] = prefill_dest


def _sync_live_nav_exports() -> None:
    """Publish synchronized live navigation & positioning state for 2D & 3D views."""
    tracker: PositionTrackerState = st.session_state["phase19_tracker"]
    fix = tracker.active_fix
    bundle = st.session_state.get("phase19_route_bundle")
    route_res = bundle.get("route") if isinstance(bundle, dict) else None
    path = list(route_res.path) if (route_res and route_res.success) else []
    nav_state = st.session_state.get("phase19_nav_state", "IDLE")
    step_idx = int(st.session_state.get("phase19_step_idx", 0))
    mode = st.session_state.get("phase19_route_mode", "wheelchair")

    next_wp = None
    if path and step_idx + 1 < len(path):
        next_wp = path[step_idx + 1]
    elif path:
        next_wp = path[-1]

    outcome: Optional[RecalculationOutcome] = st.session_state.get("phase19_last_outcome")
    st.session_state["phase19_live_nav"] = {
        "active": nav_state in ("ACTIVE", "PAUSED", "ARRIVED") and bool(path),
        "nav_state": nav_state,
        "route_mode": mode,
        "source_id": st.session_state.get("phase19_source_id"),
        "dest_id": st.session_state.get("phase19_dest_id"),
        "completed_idx": step_idx,
        "next_waypoint_id": next_wp,
        "reroute_state": outcome.state if outcome else ROUTE_ACTIVE,
        "reroute_reason": outcome.reason if outcome else "",
        "fix": fix.to_public_dict() if fix else None,
    }

    if path and len(path) >= 2:
        st.session_state["shared_route_spec"] = {
            "start_id": path[0],
            "dest_id": path[-1],
            "algorithm": "dijkstra",
            "optimize_for": "distance",
            "wheelchair": mode in ("wheelchair", "step_free", "shortest_verified_accessible"),
        }


def _compute_active_route(
    cmap: CampusMap,
    rf: RouteFinder,
    obs_manager: Any,
    source_id: str,
    dest_id: str,
    route_mode: str,
) -> Dict[str, Any]:
    bundle = find_mode_aware_route(
        campus_map=cmap,
        route_finder=rf,
        source_id=source_id,
        destination_id=dest_id,
        route_mode=route_mode,
        algorithm="dijkstra",
        optimize_for="distance",
        obstacle_manager=obs_manager,
    )
    st.session_state["phase19_route_bundle"] = bundle
    st.session_state["phase19_step_idx"] = 0
    return bundle


def _evaluate_progress_and_rerouting(
    cmap: CampusMap,
    rf: RouteFinder,
    obs_manager: Any,
    destination_changed: bool = False,
) -> None:
    """Evaluate active route against latest observed position and verified obstacles."""
    bundle = st.session_state.get("phase19_route_bundle")
    route_res = bundle.get("route") if isinstance(bundle, dict) else None
    if not route_res or not route_res.success or len(route_res.path) < 2:
        return

    tracker: PositionTrackerState = st.session_state["phase19_tracker"]
    engine: RouteRecalculationEngine = st.session_state["phase19_reroute_engine"]
    mode = st.session_state["phase19_route_mode"]
    dest_id = st.session_state["phase19_dest_id"]

    outcome = engine.evaluate_and_reroute(
        campus_map=cmap,
        route_finder=rf,
        current_path=list(route_res.path),
        destination_id=dest_id,
        fix=tracker.active_fix,
        route_mode=mode,
        algorithm="dijkstra",
        optimize_for="distance",
        obstacle_manager=obs_manager,
        destination_changed=destination_changed,
    )
    st.session_state["phase19_last_outcome"] = outcome

    if outcome.rerouted and outcome.route_result and outcome.route_result.success:
        st.session_state["phase19_route_bundle"] = {
            "route": outcome.route_result,
            "guidance": outcome.guidance_steps,
            "warnings": outcome.accessibility_warnings,
            "contains_unverified_segments": outcome.contains_unverified_segments,
            "route_mode": outcome.route_mode,
        }
        st.session_state["phase19_step_idx"] = 0
        if outcome.route_result.path:
            st.session_state["phase19_source_id"] = outcome.route_result.path[0]

    prog = outcome.progress_eval or {}
    if st.session_state["phase19_nav_state"] == "ACTIVE":
        matched_idx = prog.get("matched_step_index")
        if isinstance(matched_idx, int) and matched_idx >= 0:
            active_path = st.session_state["phase19_route_bundle"]["route"].path
            max_step = max(0, len(active_path) - 1)
            new_idx = min(matched_idx, max_step)
            if new_idx > st.session_state["phase19_step_idx"]:
                st.session_state["phase19_step_idx"] = new_idx
        if prog.get("arrived"):
            st.session_state["phase19_nav_state"] = "ARRIVED"
            active_path = st.session_state["phase19_route_bundle"]["route"].path
            st.session_state["phase19_step_idx"] = max(0, len(active_path) - 1)


def _process_sensor_bridge_event(
    event: Optional[Dict[str, Any]],
    cmap: CampusMap,
    rf: RouteFinder,
    obs_manager: Any,
    checkpoints: List[Dict[str, Any]],
) -> None:
    """Process one deduplicated postMessage event from the live GPS/QR sensor bridge."""
    if not isinstance(event, dict):
        return
    nonce = event.get("nonce")
    if nonce is None or int(nonce) <= int(st.session_state.get("phase19_last_nonce", -1)):
        return
    st.session_state["phase19_last_nonce"] = int(nonce)

    ev_type = str(event.get("event_type", ""))
    tracker: PositionTrackerState = st.session_state["phase19_tracker"]
    georef: CampusGeoreference = st.session_state["phase19_georef"]

    if ev_type == "gps_connecting":
        tracker.gps_permission_state = "prompt"
    elif ev_type == "gps_fix":
        fix = validate_gps_reading(
            lat=event.get("lat"),
            lon=event.get("lon"),
            accuracy_m=event.get("accuracy_m"),
            timestamp_s=event.get("timestamp_s"),
            georeference=georef,
            is_simulated=bool(georef.is_test_simulation),
        )
        accepted, _msg = tracker.update_from_gps(fix)
        if accepted and tracker.active_fix and tracker.active_fix.matched_location_id:
            st.session_state["phase19_source_id"] = tracker.active_fix.matched_location_id
            st.session_state["_p19_sync_src_widget"] = True
        _ = sanitize_fix_for_log(tracker.active_fix)
    elif ev_type == "gps_error":
        raw_status = str(event.get("status", LOCATION_UNAVAILABLE))
        norm_status = raw_status if raw_status in (PERMISSION_DENIED, GPS_SIGNAL_LOST, LOCATION_UNAVAILABLE) else LOCATION_UNAVAILABLE
        err_fix = PositionFix(
            status=norm_status,
            source_type="gps",
            confidence="UNKNOWN",
            timestamp_s=time.time(),
            is_live_tracking=False,
            disclosure_label=str(event.get("message") or norm_status),
        )
        tracker.update_from_gps(err_fix)
    elif ev_type == "gps_stopped":
        tracker.stop_gps_tracking()
    elif ev_type == "qr_confirmed":
        raw_tok = str(event.get("qr_token", "")).strip()
        res = resolve_qr_payload(raw_tok, cmap, checkpoints=checkpoints)
        st.session_state["phase19_qr_feedback"] = res
        if res.get("valid"):
            fix = tracker.update_from_qr(res)
            if fix.matched_location_id:
                st.session_state["phase19_source_id"] = fix.matched_location_id
                st.session_state["_p19_sync_src_widget"] = True
    elif ev_type == "qr_rejected":
        st.session_state["phase19_qr_feedback"] = {
            "valid": False,
            "error": "Detected QR checkpoint discarded by user before position lock.",
        }

    if st.session_state.get("phase19_nav_state") == "ACTIVE":
        _evaluate_progress_and_rerouting(cmap, rf, obs_manager)


def _status_badge_style(fix: Optional[PositionFix]) -> Tuple[str, str, str]:
    """Return `(badge_text, fg_color, bg_color)` honestly describing active fix."""
    if fix is None:
        return "NO POSITION SET", "#94A3B8", "rgba(148, 163, 184, 0.16)"
    if fix.is_simulated or fix.status == SIMULATED_TEST_GPS:
        return "🧪 SIMULATED TEST GPS — NOT REAL HARDWARE", "#E9D5FF", "rgba(168, 85, 247, 0.25)"
    if fix.status == QR_CHECKPOINT_CONFIRMED:
        return f"📷 QR CHECKPOINT CONFIRMED ({fix.checkpoint_id})", "#35D99A", "rgba(16, 185, 129, 0.22)"
    if fix.status == MANUAL_POSITION:
        return "📍 MANUAL POSITION — NOT LIVE TRACKING", "#FDE68A", "rgba(245, 185, 66, 0.22)"
    if fix.status in (PERMISSION_DENIED, LOCATION_UNAVAILABLE, GPS_SIGNAL_LOST):
        return f"⚠️ {fix.status}", "#FCA5A5", "rgba(239, 68, 68, 0.22)"
    if fix.status == GPS_LOW_ACCURACY:
        return f"🛰️ GPS LOW ACCURACY ({format_accuracy_honest(fix.accuracy_m)})", "#FDE68A", "rgba(245, 185, 66, 0.22)"
    return f"🛰️ {fix.status} ({format_accuracy_honest(fix.accuracy_m)})", "#7DD3FC", "rgba(56, 189, 248, 0.22)"


# ---------------------------------------------------------------------------
# PAGE BOOTSTRAP
# ---------------------------------------------------------------------------
services = get_app_services()
obs_manager = services["obstacle_manager"]
cmap = services.get("expanded_campus_map") or load_expanded_campus_map()
obs_manager.sync_obstacles_to_campus_map(cmap)
rf = services.get("expanded_route_finder") or RouteFinder(cmap)
checkpoints = load_campus_checkpoints()

all_locs = sorted(cmap.get_all_locations(), key=lambda x: (int(x.get("floor", 99)), str(x.get("name", ""))))
id_to_loc = {str(loc["id"]): loc for loc in all_locs}
valid_ids = [str(loc["id"]) for loc in all_locs]
id_to_label = {str(loc["id"]): _format_loc_label(loc) for loc in all_locs}
label_to_id = {v: k for k, v in id_to_label.items()}
all_labels = [id_to_label[nid] for nid in valid_ids]

_init_phase19_state(cmap, valid_ids)

# Ensure an initial route preview is ready immediately
if "phase19_route_bundle" not in st.session_state:
    _compute_active_route(
        cmap,
        rf,
        obs_manager,
        st.session_state["phase19_source_id"],
        st.session_state["phase19_dest_id"],
        st.session_state["phase19_route_mode"],
    )

tracker: PositionTrackerState = st.session_state["phase19_tracker"]
georef: CampusGeoreference = st.session_state["phase19_georef"]
active_fix: Optional[PositionFix] = tracker.active_fix

# ---------------------------------------------------------------------------
# HERO HEADER & LIVE POSITION STATUS
# ---------------------------------------------------------------------------
badge_txt, badge_fg, badge_bg = _status_badge_style(active_fix)
georef_txt = (
    "Calibration: Synthetic Test Harness Active"
    if georef.is_test_simulation
    else ("Calibration: Georeferenced" if georef.is_calibrated else "Calibration: UNCALIBRATED (Surveyed GCPs Needed for Real GPS Snap)")
)

render_breadcrumbs([("Overview", None), ("Navigation", None), ("Live Navigation", None)])
st.markdown(
    f"""
    <div class="hero-banner">
        <div class="hero-title">📡 Live Campus Positioning & Turn-by-Turn Navigation</div>
        <div class="hero-subtitle">
            Real-time opt-in outdoor browser GPS, indoor QR checkpoint confirmation, manual fallback positioning,
            step-by-step accessible guidance, automatic hazard detour recalculation, and 2D/3D synchronization.
        </div>
        <div class="hero-chips">
            <span class="p19-status-pill" style="color:{badge_fg}; background:{badge_bg}; border:1px solid {badge_fg};">{html_lib.escape(badge_txt)}</span>
            <span class="hero-chip">🏛️ {len(valid_ids)} JAIN Campus Nodes</span>
            <span class="hero-chip">📷 {len(checkpoints)} Proposed QR Checkpoints (Not Installed)</span>
            <span class="hero-chip">🗺️ {html_lib.escape(georef_txt)}</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if active_fix and active_fix.is_simulated:
    st.warning(
        "🧪 **SIMULATED TEST GPS — NOT REAL SURVEYED HARDWARE.** Synthetic coordinates are active strictly for navigation verification."
    )
elif active_fix and active_fix.disclosure_label:
    st.info(f"ℹ️ **Positioning Notice:** {active_fix.disclosure_label}")

# ---------------------------------------------------------------------------
# LIVE BRIDGE (GPS, QR CAMERA, VOICE GUIDANCE)
# ---------------------------------------------------------------------------
current_bundle = st.session_state.get("phase19_route_bundle") or {}
current_guidance: List[GuidanceStep] = current_bundle.get("guidance") or []
curr_step_idx = int(st.session_state.get("phase19_step_idx", 0))
nav_state = st.session_state.get("phase19_nav_state", "IDLE")

speech_key = ""
speech_text = ""
speech_kind = "info"
if nav_state == "ACTIVE" and current_guidance:
    safe_idx = min(curr_step_idx, len(current_guidance) - 1)
    active_g = current_guidance[safe_idx]
    speech_key = f"{nav_state}:{safe_idx}:{active_g.to_id}"
    speech_text = active_g.voice_text or active_g.text
    speech_kind = "warn" if active_g.accessibility_advisory else "info"
elif nav_state == "ARRIVED":
    dest_name = id_to_loc.get(st.session_state["phase19_dest_id"], {}).get("name", "your destination")
    speech_key = f"ARRIVED:{st.session_state['phase19_dest_id']}"
    speech_text = f"You have arrived at {dest_name}."
    speech_kind = "arrive"

bridge_event = render_live_sensor_bridge(
    speech_key=speech_key,
    speech_text=speech_text,
    speech_kind=speech_kind,
    key="phase19_live_sensor_bridge",
)
if bridge_event is not None:
    prev_nonce = int(st.session_state.get("phase19_last_nonce", -1))
    _process_sensor_bridge_event(bridge_event, cmap, rf, obs_manager, checkpoints)
    if int(st.session_state.get("phase19_last_nonce", -1)) != prev_nonce:
        active_fix = st.session_state["phase19_tracker"].active_fix

qr_fb = st.session_state.get("phase19_qr_feedback")
if isinstance(qr_fb, dict):
    if qr_fb.get("valid"):
        cp_info = qr_fb["checkpoint"]
        st.success(
            f"✅ **QR CHECKPOINT CONFIRMED:** `{cp_info['checkpoint_id']}` -> **{cp_info['name']}** "
            f"(`{cp_info['location_id']}`). *Discrete checkpoint confirmation only — continuous indoor tracking is unavailable.*"
        )
    elif qr_fb.get("error"):
        st.error(f"⛔ **QR Verification Rejected:** {qr_fb['error']}")

# ---------------------------------------------------------------------------
# TOP CONTROLS: STARTING POSITION (MANUAL FALLBACK), DESTINATION SEARCH & MODE
# ---------------------------------------------------------------------------
col_pos, col_dest = st.columns([1.05, 1.25], gap="medium")

with col_pos:
    with st.container(border=True):
        st.markdown("### 📍 Select Starting Location & Route Mode")
        if active_fix and active_fix.matched_location_id:
            loc_meta = id_to_loc.get(active_fix.matched_location_id, {})
            st.caption(
                f"Active Start Reference: **{loc_meta.get('name', active_fix.matched_location_id)}** "
                f"({active_fix.status} · {format_accuracy_honest(active_fix.accuracy_m)})"
            )
        elif active_fix and active_fix.latitude is not None:
            st.caption(
                f"GPS Fix: `{active_fix.latitude}, {active_fix.longitude}` ({format_accuracy_honest(active_fix.accuracy_m)}) — {active_fix.status}"
            )
        else:
            st.caption("No GPS/QR position active yet — pick any campus starting node below for manual navigation.")

        if tracker.recent_manual_ids:
            st.caption("Quick Recent Starts: " + " · ".join(f"`{rid}`" for rid in tracker.recent_manual_ids[:3]))

        src_id_curr = st.session_state["phase19_source_id"]
        if st.session_state.pop("_p19_sync_src_widget", False) and src_id_curr in id_to_label:
            st.session_state["p19_manual_start_select"] = id_to_label[src_id_curr]
        src_idx = valid_ids.index(src_id_curr) if src_id_curr in valid_ids else 0
        chosen_src_lbl = st.selectbox(
            "Manual Starting Location (Fallback / Override):",
            options=all_labels,
            index=src_idx,
            key="p19_manual_start_select",
        )
        chosen_src_id = label_to_id[chosen_src_lbl]

        mode_keys = [m[0] for m in ROUTE_MODES]
        mode_labels = {m[0]: m[1] for m in ROUTE_MODES}
        curr_mode = st.session_state["phase19_route_mode"]
        mode_idx = mode_keys.index(curr_mode) if curr_mode in mode_keys else 0
        selected_mode = st.selectbox(
            "Accessibility & Routing Mode:",
            options=mode_keys,
            format_func=lambda k: mode_labels[k],
            index=mode_idx,
            key="p19_route_mode_select",
        )
        if selected_mode != curr_mode:
            st.session_state["phase19_route_mode"] = selected_mode
            _compute_active_route(
                cmap, rf, obs_manager, st.session_state["phase19_source_id"], st.session_state["phase19_dest_id"], selected_mode
            )
            if st.session_state["phase19_nav_state"] == "ACTIVE":
                _evaluate_progress_and_rerouting(cmap, rf, obs_manager)
            st.rerun()

        m_b1, m_b2 = st.columns(2)
        with m_b1:
            if st.button("📌 Confirm Manual Position", key="p19_btn_manual_pos", width="stretch"):
                tracker.update_from_manual(chosen_src_id, cmap)
                st.session_state["phase19_source_id"] = chosen_src_id
                st.session_state["phase19_route_mode"] = selected_mode
                _compute_active_route(
                    cmap, rf, obs_manager, chosen_src_id, st.session_state["phase19_dest_id"], selected_mode
                )
                if st.session_state["phase19_nav_state"] == "ACTIVE":
                    _evaluate_progress_and_rerouting(cmap, rf, obs_manager)
                st.rerun()
        with m_b2:
            if selected_mode != st.session_state["phase19_route_mode"] or chosen_src_id != st.session_state["phase19_source_id"]:
                if st.button("🔄 Apply Start / Mode", key="p19_btn_apply_start_mode", width="stretch"):
                    st.session_state["phase19_source_id"] = chosen_src_id
                    st.session_state["phase19_route_mode"] = selected_mode
                    _compute_active_route(
                        cmap, rf, obs_manager, chosen_src_id, st.session_state["phase19_dest_id"], selected_mode
                    )
                    st.rerun()

with col_dest:
    with st.container(border=True):
        st.markdown("### 🔎 Destination Search & Selection")
        sc1, sc2, sc3 = st.columns([1.4, 0.9, 0.7])
        with sc1:
            dest_query = st.text_input(
                "Search Destination:",
                placeholder="e.g., Cyber Lab, Canteen, Elevator, Library, Main Gate...",
                key="p19_dest_search_input",
            )
        with sc2:
            cat_filter = st.selectbox(
                "Category:",
                options=["All", "Lab", "Classroom", "Elevator", "Entrance", "Cafeteria", "Library", "Sports", "Residential"],
                index=0,
                key="p19_dest_cat_filter",
            )
        with sc3:
            st.markdown("<div style='height: 24px;'></div>", unsafe_allow_html=True)
            acc_only_filter = st.checkbox("♿ Step-Free Only", value=False, key="p19_dest_acc_only")

        if dest_query.strip() or cat_filter != "All" or acc_only_filter:
            hits = search_destinations(
                query=dest_query,
                campus_map=cmap,
                category_filter=None if cat_filter == "All" else cat_filter.lower(),
                max_results=8,
            )
            if acc_only_filter:
                hits = [h for h in hits if h.wheelchair_accessible]
            st.caption(f"Found **{len(hits)}** matching destination(s)")
            for h in hits[:4]:
                hc1, hc2 = st.columns([3.0, 1.0])
                with hc1:
                    acc_sym = "♿ Step-Free" if h.wheelchair_accessible else "🪜 Stairs"
                    warn_note = " · ⚠️ Physical audit pending" if h.location_id == "OUT_DINING_COMPLEX" else ""
                    st.markdown(
                        f"**{h.name}** · `{h.building}` ({h.floor_name}) · {acc_sym}{warn_note}"
                    )
                with hc2:
                    if st.button("Select", key=f"p19_pick_{h.location_id}", width="stretch"):
                        st.session_state["phase19_dest_id"] = h.location_id
                        if h.location_id in id_to_label:
                            st.session_state["p19_dest_select"] = id_to_label[h.location_id]
                        _compute_active_route(
                            cmap,
                            rf,
                            obs_manager,
                            st.session_state["phase19_source_id"],
                            h.location_id,
                            st.session_state["phase19_route_mode"],
                        )
                        if st.session_state["phase19_nav_state"] == "ACTIVE":
                            _evaluate_progress_and_rerouting(cmap, rf, obs_manager, destination_changed=True)
                        st.rerun()

        dst_id_curr = st.session_state["phase19_dest_id"]
        dst_idx = valid_ids.index(dst_id_curr) if dst_id_curr in valid_ids else 0
        chosen_dst_lbl = st.selectbox(
            "Active Destination:",
            options=all_labels,
            index=dst_idx,
            key="p19_dest_select",
        )
        chosen_dst_id = label_to_id[chosen_dst_lbl]
        if chosen_dst_id != st.session_state["phase19_dest_id"]:
            st.session_state["phase19_dest_id"] = chosen_dst_id
            _compute_active_route(
                cmap,
                rf,
                obs_manager,
                st.session_state["phase19_source_id"],
                chosen_dst_id,
                st.session_state["phase19_route_mode"],
            )
            st.rerun()

# Re-read bundle & guidance after potential selection updates
current_bundle = st.session_state.get("phase19_route_bundle") or {}
route_res = current_bundle.get("route")
current_guidance = current_bundle.get("guidance") or []
route_warnings: List[str] = current_bundle.get("warnings") or []
active_fix = st.session_state["phase19_tracker"].active_fix

# ---------------------------------------------------------------------------
# NAVIGATION ACTION BAR
# ---------------------------------------------------------------------------
render_section_header("🧭 Live Turn-by-Turn Control Bar")
ab1, ab2, ab3, ab4, ab5, ab6 = st.columns(6)
with ab1:
    if st.session_state["phase19_nav_state"] in ("IDLE", "ARRIVED"):
        if st.button("▶️ Start Navigation", type="primary", key="p19_btn_start", width="stretch"):
            if tracker.active_fix is None:
                tracker.update_from_manual(st.session_state["phase19_source_id"], cmap)
            _compute_active_route(
                cmap,
                rf,
                obs_manager,
                st.session_state["phase19_source_id"],
                st.session_state["phase19_dest_id"],
                st.session_state["phase19_route_mode"],
            )
            st.session_state["phase19_nav_state"] = "ACTIVE"
            st.session_state["phase19_step_idx"] = 0
            _evaluate_progress_and_rerouting(cmap, rf, obs_manager)
            st.rerun()
    elif st.session_state["phase19_nav_state"] == "PAUSED":
        if st.button("▶️ Resume", type="primary", key="p19_btn_resume", width="stretch"):
            st.session_state["phase19_nav_state"] = "ACTIVE"
            _evaluate_progress_and_rerouting(cmap, rf, obs_manager)
            st.rerun()
    else:
        if st.button("⏸️ Pause", key="p19_btn_pause", width="stretch"):
            st.session_state["phase19_nav_state"] = "PAUSED"
            st.rerun()

with ab2:
    if st.button("⏹️ End Navigation", key="p19_btn_end", width="stretch"):
        st.session_state["phase19_nav_state"] = "IDLE"
        st.session_state["phase19_step_idx"] = 0
        st.session_state["phase19_last_outcome"] = None
        st.rerun()

with ab3:
    if st.button("🔄 Recalculate Route", key="p19_btn_recalc", width="stretch"):
        _compute_active_route(
            cmap,
            rf,
            obs_manager,
            st.session_state["phase19_source_id"],
            st.session_state["phase19_dest_id"],
            st.session_state["phase19_route_mode"],
        )
        _evaluate_progress_and_rerouting(cmap, rf, obs_manager)
        st.rerun()

with ab4:
    if st.button("✅ Next Waypoint", key="p19_btn_confirm_next", width="stretch"):
        if route_res and route_res.success and len(route_res.path) > 1:
            curr_idx = int(st.session_state.get("phase19_step_idx", 0))
            next_idx = min(len(route_res.path) - 1, curr_idx + 1)
            next_nid = route_res.path[next_idx]
            st.session_state["phase19_step_idx"] = next_idx
            tracker.update_from_manual(next_nid, cmap)
            if next_idx >= len(route_res.path) - 1:
                st.session_state["phase19_nav_state"] = "ARRIVED"
            elif st.session_state["phase19_nav_state"] == "IDLE":
                st.session_state["phase19_nav_state"] = "ACTIVE"
            _evaluate_progress_and_rerouting(cmap, rf, obs_manager)
            st.rerun()

with ab5:
    if st.button("🗺️ Open 2D Map", key="p19_btn_open_2d", width="stretch"):
        _sync_live_nav_exports()
        st.session_state["selected_campus_target"] = st.session_state["phase19_dest_id"]
        st.session_state["sync_focus_requested"] = True
        st.switch_page("pages/campus_map.py")

with ab6:
    if st.button("🏢 Open 3D View", key="p19_btn_open_3d", width="stretch"):
        _sync_live_nav_exports()
        st.session_state["selected_campus_target"] = st.session_state["phase19_dest_id"]
        st.session_state["sync_focus_requested"] = True
        st.switch_page("pages/3d_campus_map.py")

# ---------------------------------------------------------------------------
# ROUTE OUTCOME, WARNINGS, KPI METRICS & TURN-BY-TURN GUIDANCE
# ---------------------------------------------------------------------------
outcome_obj: Optional[RecalculationOutcome] = st.session_state.get("phase19_last_outcome")
if outcome_obj is not None:
    if outcome_obj.state == NEW_ROUTE_READY:
        st.success(f"🔄 **NEW ROUTE READY:** {outcome_obj.reason}")
    elif outcome_obj.state == DEVIATION_DETECTED:
        st.warning(f"⚠️ **DEVIATION DETECTED:** {outcome_obj.reason}")
    elif outcome_obj.state == POSITION_NEEDS_CONFIRMATION:
        st.warning(f"📍 **POSITION NEEDS CONFIRMATION:** {outcome_obj.reason}")
    elif outcome_obj.state == NO_ALTERNATIVE_ROUTE:
        st.error(f"⛔ **NO ALTERNATIVE ROUTE:** {outcome_obj.reason}")

for w_msg in route_warnings:
    st.warning(f"⚠️ **Accessibility / Verification Notice:** {w_msg}")

if not route_res or not route_res.success:
    err_txt = route_res.error_message if route_res and route_res.error_message else "No valid accessible path found between selected start and destination."
    st.error(f"🚫 **Routing Unavailable:** {err_txt}")
else:
    path = list(route_res.path)
    total_dist_m = float(route_res.total_distance)
    step_idx = min(int(st.session_state.get("phase19_step_idx", 0)), max(0, len(path) - 1))

    # Compute remaining distance & progress cleanly from verified position / confirmed step
    prog_eval = (outcome_obj.progress_eval if outcome_obj and outcome_obj.progress_eval else None) or evaluate_position_on_route(
        tracker.active_fix, path, cmap
    )
    if st.session_state["phase19_nav_state"] == "ARRIVED":
        completed_m = total_dist_m
        remaining_m = 0.0
        pct_done = 100.0
    elif prog_eval.get("progress_pct", 0.0) > 0:
        completed_m = float(prog_eval.get("completed_distance_m", 0.0))
        remaining_m = float(prog_eval.get("remaining_distance_m", total_dist_m))
        pct_done = float(prog_eval.get("progress_pct", 0.0))
    else:
        # Honest fallback based solely on confirmed discrete step index
        completed_m = sum(
            float((cmap.graph.get_edge_data(path[i], path[i + 1]) or {}).get("distance", 0.0))
            for i in range(min(step_idx, len(path) - 1))
        )
        remaining_m = max(0.0, total_dist_m - completed_m)
        pct_done = round((completed_m / total_dist_m * 100.0) if total_dist_m > 0 else 100.0, 1)

    eta_sec = int(round(remaining_m / 1.15)) if remaining_m > 0 else 0
    eta_disp = f"{eta_sec // 60}m {eta_sec % 60}s" if eta_sec >= 60 else f"{eta_sec}s"
    steps_remaining = max(0, len(current_guidance) - 1 - step_idx) if st.session_state["phase19_nav_state"] != "ARRIVED" else 0

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown(
            render_kpi_card(
                "📏 Remaining Distance",
                f"{remaining_m:.1f} m",
                f"Total: {total_dist_m:.1f} m",
                border_accent=PRIMARY_GREEN,
            ),
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            render_kpi_card(
                "⏱️ Estimated Time",
                eta_disp,
                f"State: {st.session_state['phase19_nav_state']}",
                border_accent=INFO,
            ),
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            render_kpi_card(
                "📈 Route Progress",
                f"{pct_done:.0f}%",
                f"{completed_m:.1f} m completed",
                border_accent=ACCENT_GREEN,
                value_color=ACCENT_GREEN,
            ),
            unsafe_allow_html=True,
        )
    with k4:
        next_wp_id = path[min(step_idx + 1, len(path) - 1)]
        next_wp_name = id_to_loc.get(next_wp_id, {}).get("name", next_wp_id)
        st.markdown(
            render_kpi_card(
                "🚩 Next Waypoint",
                next_wp_name[:22],
                f"{steps_remaining} step(s) left",
                border_accent=WARNING,
            ),
            unsafe_allow_html=True,
        )

    st.markdown(
        f"""
        <div class="p19-progress-track">
            <div class="p19-progress-fill" style="width: {min(100.0, max(0.0, pct_done)):.1f}%;"></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Current Active Guidance Card & Preview of Next Step
    if current_guidance:
        g_idx = min(step_idx, len(current_guidance) - 1)
        curr_g = current_guidance[g_idx]
        is_arr = st.session_state["phase19_nav_state"] == "ARRIVED"
        dest_meta = id_to_loc.get(path[-1], {})
        headline = (
            f"🎯 Arrived at {dest_meta.get('name', path[-1])}"
            if is_arr
            else f"{curr_g.icon} Step {g_idx + 1} of {len(current_guidance)}: {curr_g.text}"
        )
        sub_txt = (
            "Navigation completed cleanly. Choose a new destination above or view the destination building."
            if is_arr
            else f"Floor: {format_floor_name(curr_g.from_floor)} -> {format_floor_name(curr_g.to_floor)} · {curr_g.landmark_hint} · Distance: {curr_g.distance} m"
        )
        next_preview = (
            f"<b>Next Step:</b> {current_guidance[g_idx + 1].icon} {html_lib.escape(current_guidance[g_idx + 1].text)}"
            if (not is_arr and g_idx + 1 < len(current_guidance))
            else ("<b>Final Segment:</b> Approaching destination node." if not is_arr else "")
        )
        advisory_html = (
            f"<div style='margin-top:8px; color:#FDE68A; font-size:0.86rem;'>⚠️ {html_lib.escape(curr_g.accessibility_advisory)}</div>"
            if curr_g.accessibility_advisory
            else ""
        )

        st.markdown(
            "".join(
                [
                    '<div class="p19-step-active">',
                    '<div style="font-size:1.12rem; font-weight:800; color:#F8FAFC; margin-bottom:5px;">',
                    html_lib.escape(headline),
                    "</div>",
                    '<div style="font-size:0.88rem; color:#A7F3D0;">',
                    html_lib.escape(sub_txt),
                    "</div>",
                    advisory_html,
                    '<div style="margin-top:8px; font-size:0.85rem; color:#CBD5E1;">',
                    next_preview,
                    "</div>",
                    "</div>",
                ]
            ),
            unsafe_allow_html=True,
        )

    # Synced Live Preview Map & Step List
    _sync_live_nav_exports()
    live_overlay = st.session_state.get("phase19_live_nav")
    map_c, steps_c = st.columns([1.45, 1.0], gap="medium")

    with map_c:
        with st.container(border=True):
            st.markdown("#### 🗺️ Synchronized Live Route View")
            fig_live = create_indoor_map_figure(
                campus_map=cmap,
                floor_filter=None,
                highlight_route=path,
                selected_location_id=st.session_state["phase19_dest_id"],
                show_all_labels=False,
                accessibility_mode="wheelchair_only" if st.session_state["phase19_route_mode"] != "standard" else "all",
                live_nav_state=live_overlay,
            )
            st.plotly_chart(fig_live, width="stretch", config={"scrollZoom": True, "displayModeBar": False})

    with steps_c:
        with st.container(border=True):
            st.markdown(f"#### 📋 Turn-by-Turn Segments ({len(current_guidance)})")
            for idx_g, g in enumerate(current_guidance):
                if st.session_state["phase19_nav_state"] == "ARRIVED" or idx_g < step_idx:
                    state_tag = "✅ Completed"
                    color = "#10B981"
                elif idx_g == step_idx and st.session_state["phase19_nav_state"] == "ACTIVE":
                    state_tag = "▶ Current"
                    color = "#38BDF8"
                else:
                    state_tag = "○ Upcoming"
                    color = "#9CAFA5"
                st.markdown(
                    f"<div style='border-left:3px solid {color}; padding:6px 10px; margin-bottom:6px; background:rgba(255,255,255,0.03); border-radius:6px;'>"
                    f"<div style='font-size:0.76rem; color:{color}; font-weight:700;'>{state_tag} · Step {idx_g + 1} ({g.distance} m)</div>"
                    f"<div style='font-size:0.86rem; color:#F8FAFC;'>{g.icon} {html_lib.escape(g.text)}</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

_sync_live_nav_exports()

# ---------------------------------------------------------------------------
# INDOOR QR CHECKPOINTS SHOWCASE & PRINTABLE SIGNAGE GENERATOR
# ---------------------------------------------------------------------------
with st.expander("📷 Indoor & Campus QR Checkpoint Signage Kit (12 Proposed Nodes — Not Physically Installed)", expanded=False):
    st.info(
        "Status: **`PROPOSED_NOT_INSTALLED`** — Physical QR plaques are not deployed on campus walls yet. "
        "Visitors or evaluators can inspect, print, or enter any proposed token below in **Verify Code** to test discrete indoor positioning."
    )
    cp_map = {f"{cp['checkpoint_id']} · {cp['name']} ({cp['location_id']})": cp for cp in checkpoints}
    sel_cp_label = st.selectbox("Select Checkpoint Card to Preview / Export:", list(cp_map.keys()), key="p19_qr_card_select")
    sel_cp = cp_map[sel_cp_label]

    qc1, qc2 = st.columns([1.0, 1.5])
    with qc1:
        st.markdown(render_printable_checkpoint_card(sel_cp), unsafe_allow_html=True)
    with qc2:
        signed_tok = sign_qr_token(str(sel_cp["qr_token"]))
        st.markdown(f"**Checkpoint ID:** `{sel_cp['checkpoint_id']}`")
        st.markdown(f"**Target Node:** `{sel_cp['location_id']}` · Floor `{sel_cp['floor']}`")
        st.markdown(f"**Scannable Payload Token:** `{signed_tok}`")
        st.markdown(f"**Suggested Placement:** {sel_cp['placement_description']}")
        st.download_button(
            label="⬇️ Download QR PNG (ISO 18004)",
            data=render_qr_png_bytes(signed_tok, scale=8, quiet_zone=4),
            file_name=f"{sel_cp['checkpoint_id']}.png",
            mime="image/png",
            key="p19_dl_qr_png",
        )
        if st.button("✅ Quick-Confirm This Checkpoint Position", key="p19_quick_confirm_cp"):
            res = resolve_qr_payload(signed_tok, cmap, checkpoints=checkpoints)
            st.session_state["phase19_qr_feedback"] = res
            if res.get("valid"):
                fix = tracker.update_from_qr(res)
                if fix.matched_location_id:
                    st.session_state["phase19_source_id"] = fix.matched_location_id
                    st.session_state["_p19_sync_src_widget"] = True
                if st.session_state["phase19_nav_state"] == "ACTIVE":
                    _evaluate_progress_and_rerouting(cmap, rf, obs_manager)
            st.rerun()

# ---------------------------------------------------------------------------
# EXPLICIT TEST SIMULATION HARNESS (COLLAPSED BY DEFAULT & CLEARLY TAGGED)
# ---------------------------------------------------------------------------
with st.expander("🧪 Test Simulation Controls (Developer / Verification Harness Only)", expanded=False):
    st.warning(
        "**Non-Production Verification Harness:** Coordinates generated here use synthetic datum values (`SIMULATED TEST GPS — NOT REAL HARDWARE`) "
        "and are strictly marked as simulated in UI, 2D map, and 3D Digital Twin."
    )
    sc_col1, sc_col2, sc_col3 = st.columns(3)
    with sc_col1:
        if st.button("🛰️ Enable Synthetic Test Georef + Gate Fix", key="p19_sim_gate", width="stretch"):
            sim_geo = create_test_simulation_georeference()
            st.session_state["phase19_georef"] = sim_geo
            lat, lon = sim_geo.campus_to_latlon(20.0, 140.0)
            sim_fix = validate_gps_reading(lat, lon, accuracy_m=12.0, georeference=sim_geo, is_simulated=True)
            tracker.update_from_gps(sim_fix)
            if st.session_state["phase19_nav_state"] == "ACTIVE":
                _evaluate_progress_and_rerouting(cmap, rf, obs_manager)
            st.rerun()
    with sc_col2:
        if st.button("⚠️ Inject Off-Route High-Conf Test Fix (East)", key="p19_sim_offroute", width="stretch"):
            sim_geo = create_test_simulation_georeference()
            st.session_state["phase19_georef"] = sim_geo
            lat, lon = sim_geo.campus_to_latlon(95.0, 75.0)
            sim_fix = validate_gps_reading(lat, lon, accuracy_m=8.0, georeference=sim_geo, is_simulated=True)
            tracker.update_from_gps(sim_fix)
            if st.session_state["phase19_nav_state"] == "ACTIVE":
                _evaluate_progress_and_rerouting(cmap, rf, obs_manager)
            st.rerun()
    with sc_col3:
        if st.button("🔄 Reset Test Simulation & Georef", key="p19_sim_reset", width="stretch"):
            st.session_state["phase19_georef"] = CampusGeoreference()
            tracker.stop_gps_tracking()
            st.session_state["phase19_last_outcome"] = None
            st.rerun()
