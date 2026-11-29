# Phase 19 Report — Outdoor GPS Positioning & Honest Georeferencing

**Project:** Accessible Campus Navigator — JAIN Global Campus  
**Module Coverage:** [`modules/position_tracking.py`](../../modules/position_tracking.py), [`modules/live_browser_bridges.py`](../../modules/live_browser_bridges.py), [`modules/components/live_sensor_bridge/index.html`](../../modules/components/live_sensor_bridge/index.html)

---

## 1. Opt-In Browser Geolocation Lifecycle

- **Explicit Permission Trigger:** Location tracking never starts on page load. `navigator.geolocation.getCurrentPosition(...)` and `navigator.geolocation.watchPosition(...)` execute only inside the `btnStartGps.addEventListener("click", ...)` handler after the user presses **Start GPS Tracking**.
- **Clean Watch Termination:** Pressing **Stop Tracking** calls `navigator.geolocation.clearWatch(watchId)`, clears `watchId`, emits `gps_stopped` to Streamlit, and invokes `PositionTrackerState.stop_gps_tracking()` so no browser watcher remains active.
- **Permission & Signal Error Handling:**
  - `code === 1` -> `PERMISSION DENIED` with immediate manual/QR fallback instructions.
  - `code === 2` -> `LOCATION UNAVAILABLE` fallback cleanly without UI crash.
  - `code === 3` or reading age `> 30 s` (`validate_gps_reading`) -> `GPS SIGNAL LOST`.

## 2. Uncertainty Classification & Jitter Mitigation

- **Honest Horizontal Accuracy (`format_accuracy_honest`, `classify_gps_confidence`):**
  - `<= 12 m`: `HIGH` (`±X m reported`)
  - `<= 30 m`: `MODERATE`
  - `<= 65 m`: `LOW` (`GPS LOW ACCURACY`)
  - `> 65 m`: `UNRELIABLE`
  - Both 2D Plotly (`Accuracy (±X m)` trace) and 3D Digital Twin (`liveUserBeaconGroup` translucent horizontal disk) render the reported uncertainty circle proportionally.
- **Velocity Outlier Filtering (`apply_gps_jitter_filter`):** Rejects implausible single-step jumps (`dist / dt > 12.0 m/s` when `accuracy_m > 8.0 m`) and applies accuracy-weighted exponential smoothing (`alpha = 0.72` for `<= 10 m`, `0.45` for `<= 25 m`, `0.25` above).

## 3. Honest Georeferencing & Simulation Separation

- **`CampusGeoreference` Default State:** `is_calibrated` defaults to `False` (`"UNCALIBRATED — Surveyed WGS84 Ground Control Points Required for Live GPS Mapping"`). Calling `latlon_to_campus()` without surveyed GCP calibration raises `ValueError`; raw coordinates are displayed honestly without fabricating synthetic map positions.
- **Explicit Affine GCP Calibration (`calibrate_from_gcp_pairs`):** Requires at least `3` non-collinear surveyed Ground Control Point `(x, z, lat, lon)` pairs solved via `3x3` least squares (`_solve_3x3_least_squares`).
- **Strict Test Harness Tagging (`create_test_simulation_georeference`):** Synthetic test fixtures always set `is_test_simulation=True`, `is_simulated=True`, status `SIMULATED TEST GPS`, and banner disclosure `"SIMULATED TEST GPS — NOT REAL SURVEYED HARDWARE"`.

## 4. Trust Precedence Between GPS & Indoor QR

- `PositionTrackerState.update_from_gps()` enforces an indoor hold window (`120 s` default): once a visitor confirms an indoor checkpoint (`QR CHECKPOINT CONFIRMED` with `floor >= 0` or newer timestamp), weaker or older drifting outdoor GPS readings are ignored until the user explicitly moves outside or resets tracking.
