# Phase 19 Report — Edge CDP Browser Verification & Visual Evidence Index

**Project:** Accessible Campus Navigator — JAIN Global Campus  
**Target URL:** `http://127.0.0.1:8501`  
**Verification Engine:** Microsoft Edge Headless (`--enable-webgl --use-gl=angle --use-angle=swiftshader`) over DevTools Protocol (CDP)

---

## 1. Runtime Integrity & Responsive Layout Metrics

- **Browser Console Errors:** `0`
- **Uncaught JS Exceptions:** `0`
- **Live Camera Control Verification (`Follow User`):** `"via": "contentDocument", "active": true`
- **Captured Unique Screenshots:** `22 / 22` (`unique_md5_count = 22`)

| Viewport Profile | Client Width (px) | Scroll Width (px) | Horizontal Overflow (px) | Result |
| :--- | :---: | :---: | :---: | :---: |
| Mobile Portrait (`390x844`) | `390` | `390` | `0` | PASS |
| Compact Mobile (`360x800`) | `360` | `360` | `0` | PASS |
| Large Phone (`412x915`) | `412` | `412` | `0` | PASS |
| Mobile Landscape (`844x390`) | `844` | `844` | `0` | PASS |
| Tablet Portrait (`768x1024`) | `768` | `768` | `0` | PASS |

---

## 2. Complete 22-Screenshot Evidence Inventory

All screenshots are stored under [`SCREENSHOTS/`](SCREENSHOTS/) and verified via MD5 digest and Pillow dimension reads (`CDP_VERIFICATION_DATA.json`):

| # | Filename | Dimensions | Bytes | MD5 Digest | Verified Browser Flow |
| :-: | :--- | :---: | ---: | :--- | :--- |
| 01 | `01_live_navigation_dashboard.png` | `1920x1080` | `521634` | `f49ecddb2343fd635d8390f3ba55dff3` | Initial opt-in Live Navigation landing UI |
| 02 | `02_gps_permission_prompt_and_bridge.png` | `1920x1080` | `518600` | `a572e6df545092f47b0bca74f5222f68` | Browser geolocation active (`±14 m`, uncalibrated disclosure) |
| 03 | `03_gps_simulated_active_tracking.png` | `1920x1080` | `495350` | `abafd8112128617d2d821e68c39f28be` | Explicitly tagged `SIMULATED TEST GPS — NOT REAL HARDWARE` harness |
| 04 | `04_gps_permission_denied_fallback.png` | `1920x1080` | `495196` | `f520e9be63fc218100660a3c55ed5aae` | `PERMISSION DENIED` fallback banner in sensor bridge |
| 05 | `05_gps_stopped_cleanup.png` | `1920x1080` | `498668` | `910230eb9b089f71bc67156c3fcdeaec` | `clearWatch` cleanup (`STOPPED` status) preserving fallback |
| 06 | `06_qr_scanner_camera_fallback_ui.png` | `1920x1080` | `474286` | `843b60e87b4d7b5c2e0532ee18ab355a` | Indoor QR manual verification pending confirmation (`Confirm Position`) |
| 07 | `07_qr_checkpoint_confirmed.png` | `1920x1080` | `489914` | `d52fc90720e36981f1ebf77ed6f42b6b` | `QR CHECKPOINT CONFIRMED` (`CHK_FET_LOBBY_0F` -> `FET_G_ENTRANCE_FOYER`) |
| 08 | `08_qr_checkpoint_printable_card.png` | `1920x1080` | `607898` | `39f8f169d709521ca7c4c185c57fba25` | Expandable Printable QR Card Kit (`PROPOSED_NOT_INSTALLED`) |
| 09 | `09_manual_position_fallback.png` | `1920x1080` | `481914` | `b86bdacc5b5ae3cbc2e8be0e06b7da8b` | Confirmed `MANUAL POSITION — NOT LIVE TRACKING` state |
| 10 | `10_turn_by_turn_active_guidance.png` | `1920x1080` | `629410` | `2fb845fe6cffefe46112a439c0fb727a` | Active step guidance banner with clean HTML rendering |
| 11 | `11_wheelchair_step_free_route.png` | `1920x1080` | `630123` | `ae2170f3ac92c8809a15147bbeaf297e` | Wheelchair elevator & ramp segments checklist |
| 12 | `12_canteen_unverified_disclosure.png` | `1920x1080` | `540935` | `fa0f781d4c1ec1cd7bbabc9d20d21ec2` | `OUT_DINING_COMPLEX` route showing unverified audit warnings |
| 13 | `13_off_route_rerouting_new_route.png` | `1920x1080` | `523104` | `578857af5d3638a6bbbba7afa01be343` | Off-route east fix (`±8.0 m` simulated) & recalculation state |
| 14 | `14_waypoint_step_progression.png` | `1920x1080` | `607697` | `3e5008e6d63944e1624431aa7a86a533` | Progressed completed/current/upcoming turn-by-turn steps |
| 15 | `15_live_2d_synced_preview.png` | `1920x1080` | `628264` | `1816693c807ab088a413340d7958ab4f` | Synced embedded 2D map showing completed green vs remaining amber trace |
| 16 | `16_2d_campus_map_live_overlay.png` | `1920x1080` | `478043` | `b6be6b55ae7b3df40588b72e5ae838fa` | Cross-page 2D Campus Map showing active waypoint & route sync |
| 17 | `17_3d_digital_twin_live_beacon.png` | `1920x1080` | `634099` | `03f2fe862e9403a46bb7a2af30d99e80` | Cross-page 3D Digital Twin WebGL view with live navigation HUD |
| 18 | `18_3d_follow_user_and_dest_camera.png` | `1920x1080` | `638632` | `408aaefab496dc25ba2e546f55db7ede` | Triggered `📍 Follow User` 3D camera mode with wrapped toolbar HUD |
| 19 | `19_mobile_390x844_portrait.png` | `390x844` | `137685` | `a0b4328f551330e334b06816b0710813` | Mobile `390x844` vertical stack layout (`0 px` overflow) |
| 20 | `20_mobile_360x800_and_landscape.png` | `360x800` | `130970` | `096d54b910b48de2cba0b40f0d8c9174` | Compact `360x800` mobile layout (`0 px` overflow) |
| 21 | `21_tablet_768x1024_layout.png` | `768x1024` | `264190` | `08513e101c751076c473323acbda0665` | Tablet `768x1024` responsive composition (`0 px` overflow) |
| 22 | `22_destination_search.png` | `1920x1080` | `563041` | `7ba1dd1fc6afc458a56ee7b83b2e2119` | Smart Destination Search displaying accessibility badges & `Select` |
