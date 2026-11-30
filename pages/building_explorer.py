"""Building Explorer Page - Complete JAIN Global Campus Directory & Facility Inspector."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from modules.campus_expansion import (
    MAP_LAYER_CATALOG,
    compute_campus_expansion_stats,
    filter_locations_by_layers,
    get_building_details,
    get_campus_buildings,
    load_expanded_campus_map,
)
from modules.destination_search import search_destinations
from modules.navigation_instructions import format_floor_name
from modules.ui_theme import (
    ACCENT_GREEN,
    PRIMARY_GREEN,
    SECONDARY_TEXT,
    WARNING,
    WHITE,
    apply_custom_theme,
    get_app_services,
    render_empty_state,
    render_kpi_card,
    render_page_header,
    render_section_header,
)

apply_custom_theme()
services = get_app_services()
obs_manager = services["obstacle_manager"]

cmap = services.get("expanded_campus_map") or load_expanded_campus_map()
obs_manager.sync_obstacles_to_campus_map(cmap)
stats = services.get("expanded_stats") or compute_campus_expansion_stats(cmap)
buildings = get_campus_buildings(cmap)

render_page_header(
    "🏛️ Campus Building Explorer & Facility Directory",
    "Browse every academic building, residential hostel complex, dining hall, sports plaza, parkland pond, and indoor FET facility across JAIN Global Campus — with direct handoff to 2D Map, 3D Digital Twin, and Route Planner.",
    chips=[
        f"🏢 {stats['total_buildings']} Campus Structures",
        f"📍 {stats['total_locations']} Navigable Locations",
        f"🛣️ {stats['total_pathways']} Pedestrian Pathways",
        "♿ Accessibility & Confidence Audited",
    ],
    breadcrumbs=["Overview", "Navigation", "Building Explorer"],
)

st.markdown(
    """
    <div class="disclaimer-banner">
        <b>🔎 Data Scope & Honesty Notice:</b> Indoor room-level navigation is available exclusively inside the
        <b>5-Floor FET Main Building (Tier 1, 67 rooms/cores)</b>, which is supported by five official evacuation floor plans.
        Hostels, Dining Complex, East Academic Cluster, Administration Block, Colosseum, Cricket Stadium, and Aquatics Center
        are modeled from aerial imagery as <b>Tier 2/3 exterior campus targets</b> (Boys'/Girls' hostel split, medical center,
        and bus bay signage remain unconfirmed in source imagery).
    </div>
    """,
    unsafe_allow_html=True,
)

# --- DIRECTORY SUMMARY KPIS ---
k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(
        render_kpi_card(
            title="Campus Buildings",
            value=stats["total_buildings"],
            desc=f"{stats['indoor_navigable_buildings']} 5-Floor Indoor · {stats['exterior_modeled_buildings']} Exterior Complex",
            border_accent=PRIMARY_GREEN,
            value_color=WHITE,
        ),
        unsafe_allow_html=True,
    )
with k2:
    st.markdown(
        render_kpi_card(
            title="Mapped Destinations",
            value=stats["total_locations"],
            desc=f"{stats['indoor_locations']} FET Indoor · {stats['outdoor_locations']} Outdoor Grounds",
            border_accent=ACCENT_GREEN,
            value_color=ACCENT_GREEN,
        ),
        unsafe_allow_html=True,
    )
with k3:
    st.markdown(
        render_kpi_card(
            title="Sports & Open Gardens",
            value=stats["sports_recreation_zones"] + stats["garden_open_space_zones"],
            desc=f"{stats['sports_recreation_zones']} Sports Arenas/Courts · {stats['garden_open_space_zones']} Parks/Lawns",
            border_accent="#38BDF8",
            value_color="#38BDF8",
        ),
        unsafe_allow_html=True,
    )
with k4:
    st.markdown(
        render_kpi_card(
            title="Hostels & Dining Hubs",
            value=stats["hostel_complexes"] + stats["dining_facilities"],
            desc=f"{stats['hostel_complexes']} Hostel Complexes · {stats['dining_facilities']} Dining Hall",
            border_accent="#F5B942",
            value_color="#F5B942",
        ),
        unsafe_allow_html=True,
    )

st.markdown("---")

# --- SEARCH & LAYER FILTER BAR ---
st.markdown("### 🔍 Search All 88 Campus Facilities & Zones")
f1, f2, f3, f4 = st.columns([2.0, 1.3, 1.1, 0.9])
with f1:
    dir_query = st.text_input(
        "Search Facility, Building, Lab or Service:",
        placeholder="Try: Hostel, Dining, Playground, Cricket, Pool, HPC Lab, Dean, Pond...",
        key="dir_search_query",
    )
with f2:
    layer_choice = st.selectbox(
        "Category / Map Layer:",
        options=[lbl for _, lbl in MAP_LAYER_CATALOG],
        index=0,
        key="dir_layer_filter",
    )
    selected_layer_id = next((lid for lid, lbl in MAP_LAYER_CATALOG if lbl == layer_choice), "all_campus")
with f3:
    floor_choice = st.selectbox(
        "Building Level:",
        options=["All Levels", "Outdoor Grounds (-1)", "FET Ground (0)", "FET 1st (1)", "FET 2nd (2)", "FET 3rd (3)", "FET 4th (4)"],
        index=0,
        key="dir_floor_filter",
    )
    floor_map_val = {
        "All Levels": None,
        "Outdoor Grounds (-1)": -1,
        "FET Ground (0)": 0,
        "FET 1st (1)": 1,
        "FET 2nd (2)": 2,
        "FET 3rd (3)": 3,
        "FET 4th (4)": 4,
    }[floor_choice]
with f4:
    st.markdown("<div style='height: 26px;'></div>", unsafe_allow_html=True)
    wc_only = st.checkbox("♿ Step-Free Only", value=False, key="dir_wc_only")

# --- TIERED BUILDING GALLERY ---
render_section_header(
    "🏢 Campus Buildings & Complexes",
    "Aerial-derived campus structures paired with official FET evacuation plan levels.",
)
layer_filtered_blds = [
    b for b in buildings
    if selected_layer_id == "all_campus" or str(b.get("layer", "")).lower() == selected_layer_id
]
if dir_query.strip():
    ql = dir_query.strip().lower()
    filtered_blds = [
        b for b in layer_filtered_blds
        if ql in b["name"].lower()
        or ql in b.get("short_label", "").lower()
        or ql in b.get("category", "").lower()
        or ql in b.get("description", "").lower()
    ]
else:
    filtered_blds = layer_filtered_blds

if not filtered_blds:
    render_empty_state(
        "No Matching Campus Buildings",
        "No buildings match your current search or layer filter. Clear filters to view all 11 campus structures.",
        icon="🏛️",
    )
    if st.button("🔄 Reset Explorer Filters", key="dir_reset_bld_filters"):
        for k_reset in ("dir_search_input", "dir_layer_sel", "dir_floor_sel", "dir_wc_only"):
            st.session_state.pop(k_reset, None)
        st.rerun()
else:
    for idx in range(0, len(filtered_blds), 2):
        row_cols = st.columns(2, gap="medium")
        for c_i, bld in enumerate(filtered_blds[idx : idx + 2]):
            with row_cols[c_i]:
                b_det = get_building_details(bld["id"], cmap) or {}
                tier = int(bld.get("tier", 2))
                indoor_ok = bool(bld.get("indoor_navigation_supported", False))
                tier_badge = (
                    "TIER 1 · 5F INDOOR + EXTERIOR" if tier == 1
                    else ("TIER 2 · AERIAL COMPLEX" if tier == 2 else "TIER 3 · CAMPUS ZONE")
                )
                tier_col = "#35D99A" if tier == 1 else ("#38BDF8" if tier == 2 else "#F5B942")
                verif = bld.get("verification_status", "IMAGE_DERIVED")
                nearby = b_det.get("nearby_facilities", [])[:3]
                nearby_str = ", ".join(f"{n['name'].split('(')[0].strip()} ({n['distance_m']}m)" for n in nearby) if nearby else "Connected via perimeter loop"

                with st.container(border=True):
                    st.markdown(
                        f"""
                        <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px; margin-bottom:6px;">
                            <div style="font-size:1.05rem; font-weight:800; color:#F8FAFC;">{bld['name']}</div>
                            <span style="background:rgba(16,185,129,0.12); color:{tier_col}; border:1px solid {tier_col}; padding:2px 7px; border-radius:4px; font-size:9.5px; font-weight:800; white-space:nowrap;">
                                {tier_badge}
                            </span>
                        </div>
                        <div style="font-size:0.82rem; color:#9CAFA5; margin-bottom:6px;">
                            <b>Floors:</b> {bld.get('floors', 1)} ·
                            <b>Indoor Routing:</b> {'✅ Full 0F-4F' if indoor_ok else '🚪 Exterior Approach'} ·
                            <b>Data:</b> {verif} ({bld.get('confidence_level', 'Moderate')})
                        </div>
                        <div style="font-size:0.84rem; color:#CBD5E1; line-height:1.45; margin-bottom:8px;">
                            {bld.get('description', '')}
                        </div>
                        <div style="font-size:0.78rem; color:#A7F3D0; margin-bottom:8px;">
                            <b>Nearby:</b> {nearby_str}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    b_act1, b_act2, b_act3, b_act4 = st.columns(4)
                    with b_act1:
                        if st.button("🗺️ 2D Map", key=f"dir_2d_{bld['id']}", width="stretch"):
                            st.session_state["selected_campus_target"] = bld["id"]
                            st.session_state["sync_focus_requested"] = True
                            st.switch_page("pages/campus_map.py")
                    with b_act2:
                        if st.button("🏢 3D Twin", key=f"dir_3d_{bld['id']}", width="stretch"):
                            st.session_state["selected_campus_target"] = bld["id"]
                            st.session_state["sync_focus_requested"] = True
                            st.switch_page("pages/3d_campus_map.py")
                    with b_act3:
                        if st.button("🧭 Route", key=f"dir_nav_{bld['id']}", width="stretch"):
                            target_nid = bld.get("primary_node_id")
                            st.session_state["nav_prefill_dest"] = target_nid
                            st.session_state["selected_campus_target"] = bld["id"]
                            if target_nid:
                                st.session_state["shared_route_spec"] = {
                                    "start_id": "OUT_GATE_MAIN",
                                    "dest_id": target_nid,
                                    "algorithm": "dijkstra",
                                    "wheelchair": True,
                                }
                            st.switch_page("pages/navigation.py")
                    with b_act4:
                        if st.button("📡 Live Nav", key=f"dir_live_{bld['id']}", width="stretch"):
                            target_nid = bld.get("primary_node_id")
                            if target_nid:
                                st.session_state["phase19_prefill_dest"] = target_nid
                            st.session_state["selected_campus_target"] = bld["id"]
                            st.switch_page("pages/live_navigation.py")

st.markdown("---")

# --- SEARCHABLE CAMPUS FACILITY INDEX (ALL 88 NODES) ---
st.markdown("### 📋 Searchable Campus Facility Index")
raw_matches = search_destinations(
    query=dir_query,
    campus_map=cmap,
    floor_filter=floor_map_val,
    max_results=100,
)
allowed_ids = filter_locations_by_layers(cmap, [selected_layer_id])
filtered_matches = [
    m for m in raw_matches
    if m.location_id in allowed_ids and (not wc_only or m.wheelchair_accessible)
]

st.caption(f"Showing **{len(filtered_matches)}** of **{stats['total_locations']}** JAIN Global Campus destinations")

if filtered_matches:
    rows = []
    for m in filtered_matches:
        rows.append(
            {
                "ID": m.location_id,
                "Facility Name": m.name,
                "Building": m.building,
                "Level": format_floor_name(m.floor),
                "Category": m.category.capitalize(),
                "Wheelchair": "✅ Yes" if m.wheelchair_accessible else "🪜 Stairs",
                "Verification": f"{m.verification_status} ({m.confidence_level})",
            }
        )
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=360)

    sel_opts = {
        f"[{'Outdoor' if m.floor == -1 else f'Floor {m.floor}'}] {m.name} ({m.location_id})": m.location_id
        for m in filtered_matches
    }
    q_col1, q_col2, q_col3, q_col4 = st.columns([2.4, 0.9, 0.9, 0.9])
    with q_col1:
        chosen_lbl = st.selectbox("Quick Jump Target:", options=list(sel_opts.keys()), key="dir_quick_jump_sel")
        chosen_id = sel_opts[chosen_lbl]
    with q_col2:
        st.markdown("<div style='height: 26px;'></div>", unsafe_allow_html=True)
        if st.button("🗺️ 2D Map", key="dir_jump_2d", width="stretch"):
            st.session_state["selected_campus_target"] = chosen_id
            st.session_state["sync_focus_requested"] = True
            st.switch_page("pages/campus_map.py")
    with q_col3:
        st.markdown("<div style='height: 26px;'></div>", unsafe_allow_html=True)
        if st.button("🏢 3D Twin", key="dir_jump_3d", width="stretch"):
            st.session_state["selected_campus_target"] = chosen_id
            st.session_state["sync_focus_requested"] = True
            st.switch_page("pages/3d_campus_map.py")
    with q_col4:
        st.markdown("<div style='height: 26px;'></div>", unsafe_allow_html=True)
        if st.button("🧭 Navigate", key="dir_jump_nav", width="stretch", type="primary"):
            st.session_state["nav_prefill_dest"] = chosen_id
            st.session_state["selected_campus_target"] = chosen_id
            st.session_state["shared_route_spec"] = {
                "start_id": "OUT_GATE_MAIN",
                "dest_id": chosen_id,
                "algorithm": "dijkstra",
                "wheelchair": True,
            }
            st.switch_page("pages/navigation.py")
else:
    render_empty_state(
        "No Matching Facilities Found",
        "No indoor rooms or outdoor landmarks match your query, level, and accessibility filters.",
        icon="🔎",
    )
    if st.button("🔄 Clear Facility Filters", key="dir_reset_loc_filters"):
        for k_reset in ("dir_search_input", "dir_layer_sel", "dir_floor_sel", "dir_wc_only"):
            st.session_state.pop(k_reset, None)
        st.rerun()
