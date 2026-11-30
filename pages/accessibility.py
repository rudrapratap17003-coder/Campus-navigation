"""Accessibility Page - Systemic accessibility assessment, classifications, and infrastructure audits."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from modules.accessibility import AccessibilityClassification, AccessibilityEngine
from modules.campus_expansion import load_expanded_campus_map
from modules.campus_map import validate_campus_graph
from modules.ui_theme import (
    ACCENT_GREEN,
    ERROR,
    INFO,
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

render_page_header(
    "♿ Accessibility Intelligence & Infrastructure Audit",
    "Comprehensive heuristic accessibility evaluation across all surveyed campus pathways, architectural connectors, and assistive mobility infrastructure.",
    chips=["♿ Heuristic Routing Ratings", "🛡️ Graph Validated", "📐 130 Pathways"],
    breadcrumbs=["Overview", "Accessibility & Operations", "Accessibility Overview"],
)

# Dataset Selector
c_acc1, c_acc2 = st.columns([2.6, 1.4])
with c_acc1:
    acc_env_choice = st.radio(
        "🏛️ Target Campus Model:",
        options=[
            "JAIN Global Campus Digital Twin (88 Locations, 130 Pathways)",
            "Schematic Benchmark Model (15 Locations, 17 Pathways)",
        ],
        index=0,
        horizontal=True,
        key="accessibility_env_choice",
    )
is_jain = "JAIN" in acc_env_choice

cmap = (services.get("expanded_campus_map") or load_expanded_campus_map()) if is_jain else services["campus_map"]
services["obstacle_manager"].sync_obstacles_to_campus_map(cmap)
if is_jain and services.get("expanded_accessibility_engine"):
    acc_engine = services["expanded_accessibility_engine"]
elif not is_jain and services.get("accessibility_engine"):
    acc_engine = services["accessibility_engine"]
else:
    acc_engine = AccessibilityEngine(cmap)
summary = acc_engine.get_accessibility_summary()
graph_report = validate_campus_graph(cmap)

# Mandatory Disclaimer
st.markdown(
    """
    <div class="disclaimer-banner">
        <b>⚖️ Heuristic Rating Disclaimer:</b> The accessibility scores (0–100) and classifications displayed here
        are algorithmic heuristics designed strictly for route selection and navigation planning.
        They do <b>not</b> constitute official, certified architectural, building-code, or ADA compliance ratings.
    </div>
    """,
    unsafe_allow_html=True,
)

# --- CLASSIFICATION TAXONOMY CARDS ---
st.markdown("### 📚 Standardized Accessibility Classification Framework")

col1, col2, col3 = st.columns(3)
with col1:
    st.markdown(
        """
        <div class="ui-card" style="border-left: 4px solid #35D99A;">
            <div style="font-weight: 700; color: #35D99A; margin-bottom: 6px; font-size: 1rem;">🟢 Fully Accessible</div>
            <div style="font-size: 0.84rem; color: #9CAFA5; line-height: 1.5;">
                Step-free, flat, or equipped with code-compliant access ramps or elevators. Completely barrier-free for independent wheelchair users.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with col2:
    st.markdown(
        """
        <div class="ui-card" style="border-left: 4px solid #F5B942;">
            <div style="font-weight: 700; color: #F5B942; margin-bottom: 6px; font-size: 1rem;">🟡 Accessible with Assistance</div>
            <div style="font-size: 0.84rem; color: #9CAFA5; line-height: 1.5;">
                Passable for wheelchairs, but features steep ramp gradients, heavy manual doors, or long continuous runs requiring assistance.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with col3:
    st.markdown(
        """
        <div class="ui-card" style="border-left: 4px solid #F87171;">
            <div style="font-weight: 700; color: #F87171; margin-bottom: 6px; font-size: 1rem;">🔴 Not Wheelchair Accessible</div>
            <div style="font-size: 0.84rem; color: #9CAFA5; line-height: 1.5;">
                Contains physical steps or staircases without an elevator or ramp alternative. Impassable for wheeled mobility devices.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

col4, col5 = st.columns(2)
with col4:
    st.markdown(
        """
        <div class="ui-card" style="border-left: 4px solid #EF4444;">
            <div style="font-weight: 700; color: #EF4444; margin-bottom: 6px; font-size: 1rem;">⛔ Temporarily Blocked</div>
            <div style="font-size: 0.84rem; color: #9CAFA5; line-height: 1.5;">
                Pathway is currently closed or impassable due to active maintenance, construction work, or verified hazard reports.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with col5:
    st.markdown(
        """
        <div class="ui-card" style="border-left: 4px solid #9CAFA5;">
            <div style="font-weight: 700; color: #9CAFA5; margin-bottom: 6px; font-size: 1rem;">⚪ Unknown Accessibility</div>
            <div style="font-size: 0.84rem; color: #9CAFA5; line-height: 1.5;">
                Accessibility status is unverified or missing required physical attribute surveys in the dataset.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("---")

# --- NETWORK ACCESSIBILITY SUMMARY ---
st.markdown("### 📊 Campus Infrastructure Overview")
m1, m2, m3, m4 = st.columns(4)
with m1:
    st.metric("Overall Accessibility Score", f"{summary['average_pathway_score']} / 100")
with m2:
    st.metric("Accessible Pathways", f"{summary['accessible_pathways']} / {summary['total_pathways']}")
with m3:
    st.metric("Elevator Connectors", f"{summary['elevator_pathways']} Hubs")
with m4:
    st.metric("Dedicated Access Ramps", f"{summary['ramp_pathways']} Ramps")

# --- GRAPH TOPOLOGY & INTEGRITY VALIDATION ---
with st.expander(
    f"🔎 Automated Campus Graph Integrity & Topology Validation — {'PASSED ✅' if graph_report.is_valid else 'ISSUES DETECTED ⚠️'}",
    expanded=True,
):
    g1, g2, g3, g4, g5, g6 = st.columns(6)
    with g1:
        st.metric("Total Nodes", graph_report.total_nodes)
    with g2:
        st.metric("Valid Edges", f"{graph_report.valid_edges} / {graph_report.total_edges}")
    with g3:
        st.metric("Duplicate Edges", len(graph_report.duplicate_edges))
    with g4:
        st.metric("Components", graph_report.connected_components)
    with g5:
        st.metric("Wheelchair Components", graph_report.wheelchair_connected_components)
    with g6:
        st.metric("Missing Floor Links", len(graph_report.missing_floor_transitions))

    if graph_report.is_valid:
        st.success(
            f"All {graph_report.total_nodes} nodes, {graph_report.total_edges} pathways, vertical floor transitions, "
            "and accessibility attributes passed topological integrity checks."
        )
    else:
        st.warning(
            f"Detected issues — Invalid edges: {len(graph_report.invalid_edges)}, "
            f"Unreachable nodes: {len(graph_report.unreachable_locations)}, "
            f"Metadata issues: {len(graph_report.invalid_accessibility_metadata)}."
        )

st.markdown("---")

# --- DETAILED PATHWAYS TABLE ---
render_section_header(
    "🔍 Complete Pathway Accessibility Inventory",
    "Filter individual corridor segments, ramps, elevators, and stair connectors by keyword or classification.",
)

pathway_records = []
for u, v, data in cmap.graph.edges(data=True):
    assessment = acc_engine.check_path_accessibility(u, v, data)
    u_name = cmap.get_location(u)["name"]
    v_name = cmap.get_location(v)["name"]
    pathway_records.append(
        {
            "Connection": f"{u} ↔ {v}",
            "Locations": f"{u_name} ↔ {v_name}",
            "Distance (m)": data.get("distance"),
            "Time (s)": data.get("estimated_time"),
            "Classification": assessment.classification,
            "Score": assessment.score,
            "Wheelchair Friendly": "Yes" if assessment.wheelchair_accessible else "No",
            "Has Ramp": "Yes" if assessment.has_ramp else "No",
            "Has Elevator": "Yes" if assessment.has_elevator else "No",
            "Has Stairs": "Yes" if assessment.has_stairs else "No",
            "Status": assessment.status.capitalize(),
        }
    )

df_pathways = pd.DataFrame(pathway_records)
pf1, pf2, pf3 = st.columns([2, 1.4, 1.1])
with pf1:
    pw_search = st.text_input(
        "Filter Pathways by Location or ID:",
        placeholder="e.g. FET, Elevator, Gate, Canteen...",
        key="acc_pathway_search",
    )
with pf2:
    cls_opts = ["All Classifications"] + sorted(df_pathways["Classification"].unique().tolist()) if not df_pathways.empty else ["All Classifications"]
    pw_class = st.selectbox("Classification Tier:", options=cls_opts, key="acc_pathway_class")
with pf3:
    st.markdown("<div style='height: 26px;'></div>", unsafe_allow_html=True)
    pw_wc_only = st.checkbox("♿ Step-Free Only", value=False, key="acc_pathway_wc_only")

filtered_df = df_pathways
if not filtered_df.empty:
    if pw_search.strip():
        q_pw = pw_search.strip().lower()
        filtered_df = filtered_df[
            filtered_df["Connection"].str.lower().str.contains(q_pw, na=False)
            | filtered_df["Locations"].str.lower().str.contains(q_pw, na=False)
        ]
    if pw_class != "All Classifications":
        filtered_df = filtered_df[filtered_df["Classification"] == pw_class]
    if pw_wc_only:
        filtered_df = filtered_df[filtered_df["Wheelchair Friendly"] == "Yes"]

if filtered_df.empty:
    render_empty_state(
        "No Pathways Match Filters",
        "Try clearing the search query or relaxing the classification or step-free requirement.",
        icon="🛤️",
    )
else:
    st.caption(f"Showing {len(filtered_df)} of {len(df_pathways)} surveyed pathways.")
    st.dataframe(filtered_df, width="stretch", hide_index=True)

st.markdown("---")

# --- INDIVIDUAL LOCATION INSPECTOR ---
st.markdown("### 🎯 Single Location Accessibility Inspector")
loc_options = {
    f"[{loc['id']}] {loc['name']} (Floor {loc['floor']})": loc["id"]
    for loc in cmap.get_all_locations()
}
selected_loc_label = st.selectbox("Select Target Location to Inspect:", options=list(loc_options.keys()))
inspected_id = loc_options[selected_loc_label]

loc_assessment = acc_engine.check_location_accessibility(inspected_id)

col_info1, col_info2, col_info3, col_info4 = st.columns(4)
with col_info1:
    st.metric("Location Score", f"{loc_assessment.score} / 100")
with col_info2:
    st.metric("Classification", loc_assessment.display_classification or loc_assessment.classification)
with col_info3:
    st.metric(
        "Accessible Connections",
        f"{loc_assessment.accessible_connections} / {loc_assessment.total_connections}",
    )
with col_info4:
    st.metric("Data Verification", loc_assessment.verification_status)

amenities = []
if loc_assessment.has_accessible_restroom:
    amenities.append("♿ Accessible Restroom Facility")
if loc_assessment.is_elevator_hub:
    amenities.append("🛗 Multi-Floor Elevator Hub")
if loc_assessment.has_ramp_access:
    amenities.append("♿ Ramp-Equipped Entryway")

if amenities:
    st.success("Special Amenities Present: " + " · ".join(amenities))
else:
    st.info("Standard indoor campus node without dedicated mobility specialty fixtures.")

if loc_assessment.warnings:
    for w in loc_assessment.warnings:
        st.warning(f"⚠️ {w}")
