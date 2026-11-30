# Phase Master Audit — Initial Website UI/UX & Performance Baseline

**Project:** Accessible Campus Navigator — JAIN Global Campus  
**Audit Date:** 2026-11-30  
**Target URL:** `http://127.0.0.1:8501`  
**Audit Method:** Full source inspection across `main.py`, `modules/ui_theme.py`, and all 10 `pages/*.py` files combined with live headless Microsoft Edge CDP automation across Desktop (`1920x1080`), Laptop (`1366x768`, `1280x720`), Tablet (`768x1024`), and Mobile (`390x844`, `360x800`).

---

## 1. Inventory of Discovered Pages (10 Existing Pages)

1. `pages/dashboard.py` — **Dashboard** (Landing / Overview analytics)
2. `pages/login.py` — **Sign In / Register** (Auth, Registration, Profile, Admin Bootstrap)
3. `pages/live_navigation.py` — **Live Navigation** (Browser GPS, Proposed QR checkpoints, Turn-by-Turn guidance)
4. `pages/navigation.py` — **Find Accessible Route** (Dijkstra / BFS Route Planner + step list)
5. `pages/campus_map.py` — **Campus Map** (2D Plotly Interactive Campus & FET Map)
6. `pages/3d_campus_map.py` — **3D Campus Map** (Three.js Digital Twin + First-Person Walking)
7. `pages/building_explorer.py` — **Building Explorer** (Searchable Campus Directory & Facility Index)
8. `pages/accessibility.py` — **Accessibility Overview** (Classification Framework, Topology Health, Location Audit)
9. `pages/obstacle_reports.py` — **Obstacle Reports** (Community Reporting + Staff Verification Queue)
10. `pages/admin_management.py` — **Administrative Console** (RBAC-restricted User Governance, Obstacle Queue, Audit Logs)

---

## 2. Live Browser Baseline Measurements (`baseline_audit_telemetry.json`)

| Page | Switch Time (ms) | Horizontal Overflow (px) | Clipped Buttons | Small Controls (<32 px H) | Notes / Visual Evidence |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Dashboard | `6026.2` | `0` | `0` | `39` | `before_01_dashboard.png` — Analytics heavy; missing Quick Actions / Shortcuts; slow initial calculation |
| Sign In / Register | `1873.2` | `0` | `0` | `5` | `before_02_login.png` — Split floating card above Bootstrap Wizard form |
| Live Navigation | `9311.3` | `0` | `0` | `3` | `before_03_live_navigation.png` — All 6 action buttons identical bright green; **4 KPI cards omitted from DOM** (missing `st.markdown`) |
| Find Accessible Route | `1840.3` | `0` | `0` | `6` | `before_04_find_accessible_route.png` — Heavy green pills compete with secondary actions & primary CTA |
| Campus Map (2D) | `4355.4` | `0` | `0` | `24` | `before_05_campus_map_2d.png` — Broken empty `border=True` wrapper on "Building Floor Filter"; missing `.hero-chip-container` spacing |
| 3D Campus Map | `7505.1` | `0` | `0` | `12` | `before_06_campus_map_3d.png` — Route planning container splits mid-form; `"79"` stale copy; `NameError` risk in saved routes |
| Building Explorer | `4571.3` | `0` | `0` | `3` | `before_07_building_explorer.png` — Repeating card rows; uniform bright green mini-buttons across all 11 cards |
| Accessibility Overview | `2417.5` | `0` | `0` | `7` | `before_08_accessibility_overview.png` — Good structure, lacks search/filter bar on 130-row pathway table |
| Obstacle Reports | `2437.2` | `0` | `0` | `7` | `before_09_obstacle_reports.png` — `"79 Locations"` stale label; raw exception text surfaced in error banners |
| Admin Console (Guest URL) | — | `0` | `0` | `41` | `before_10_admin_unauthorized.png` — Direct `/admin_management` triggers Toast "Page not found" console message in Guest mode |

- **Initial Load Time (`http://127.0.0.1:8501`):** `1699.9 ms`
- **Mobile & Tablet Overflow Check:** `0 px` at `1366x768`, `1280x720`, `768x1024`, `390x844` (`before_11_mobile_dashboard_390.png`), and `360x800`
- **Browser Console Errors:** `1` (`The page that you have requested does not seem to exist. Running the app's main page.` on `/admin_management` guest test)

---

## 3. Concrete Defects & UX Issues Identified for Remediation

### A. Functional & Rendering Defects
1. **`pages/live_navigation.py` (lines 783–792):** Calls `render_kpi_card(...)` 4 times without `st.markdown(..., unsafe_allow_html=True)`, silently discarding the HTML strings so the 4 live telemetry KPI cards (`Remaining Distance`, `Estimated Time`, `Route Progress`, `Next Waypoint`) never appear on screen.
2. **`pages/3d_campus_map.py` (lines 350, 449, 466, 482):**
   - `"🚀 Load Route"` inside Saved Favourite Routes calls `nav_session.start_preview(...)` before `nav_session` is defined at line 499 (`NameError`).
   - `"⭐ Bookmark Place"` references `dest_label` which can be undefined when `matched_dest_id` is active (`NameError`).
   - `"🎯 Destination"` on Saved Places sets `"3d_matched_dest_select"` to a raw location ID instead of selecting the matching dropdown label in `"3d_route_dest"`.
   - `with st.container(border=True):` closes prematurely after the search input (line 348), leaving destination filters and primary button unframed below the card.
3. **`pages/campus_map.py` (lines 192–194):** `with st.container(border=True):` wraps only the `Building Floor Filter` heading due to unindented widgets beneath it (confirmed visually in `before_05_campus_map_2d.png`).
4. **Error Leakage:** `pages/login.py`, `pages/admin_management.py`, and `pages/obstacle_reports.py` interpolate raw `except Exception as ex:` strings directly into `st.error(...)` instead of logging server-side and displaying safe, clear user guidance.

### B. Performance & Reruns
5. Every page switch invokes `load_expanded_campus_map()`, constructs new `RouteFinder(cmap)` / `AccessibilityEngine(cmap)` instances, and runs `obs_manager.sync_obstacles_to_campus_map(cmap)` + database analytics repeatedly, causing `4.3 s` to `9.3 s` transition times on major pages (`Dashboard`, `Live Navigation`, `3D Campus Map`, `Campus Map`, `Building Explorer`).

### C. Design System, Hierarchy, Navigation & Microcopy
6. **Button Visual Hierarchy:** `div.stButton > button` paints both primary and secondary Streamlit buttons as bold emerald green gradients (`before_03_live_navigation.png`, `before_04_find_accessible_route.png`, `before_07_building_explorer.png`). Need distinct CSS styling between `button[kind="primary"]`, `button[kind="secondary"]`, `button[kind="tertiary"]`, form submit buttons, and disabled states, plus crisp focus-visible rings (`>= 40px` comfortable height where usable).
7. **Tokenization & Layout Polish:** Mixed inline colors/border-radii (`rgba(13,31,24,0.85)`, missing `.hero-chip-container` styling) should be unified under `:root` CSS custom properties and shared HTML helpers (`render_page_header`, `render_breadcrumbs`, `render_empty_state`, `render_status_banner`, `safe_error_message`).
8. **Dashboard Information Hierarchy (`pages/dashboard.py`):** Lacks top Quick Actions ("Find Accessible Route", "Live Navigation", "2D Map", "3D Digital Twin", "Building Explorer", "Report Obstacle") and Popular Campus Shortcuts before heavy charts.
9. **Sidebar & Breadcrumb Clarity (`main.py`):** Guest sidebar shows `"Account Access"` above `"Overview / Dashboard"`. Grouping `"Overview"`, `"Navigation"`, `"Campus & Safety"`, and `"Account / Governance"` consistently across roles with subtle page breadcrumbs improves spatial orientation.
10. **Stale Copy:** `pages/obstacle_reports.py` (`"79 Locations"`) and `pages/3d_campus_map.py` (`"79 campus locations"`, `"79 locations and 106 pathways"`) reference pre-Phase-17 counts instead of live counts (`88` locations, `130` pathways).
