# Phase 19 Report — Privacy, Security & Permission Safeguards

**Project:** Accessible Campus Navigator — JAIN Global Campus  
**Module Coverage:** [`modules/position_tracking.py`](../../modules/position_tracking.py), [`modules/qr_checkpoints.py`](../../modules/qr_checkpoints.py), [`modules/components/live_sensor_bridge/index.html`](../../modules/components/live_sensor_bridge/index.html)

---

## 1. Zero Unprompted Sensor Activation

- **Geolocation:** `navigator.geolocation.getCurrentPosition` and `watchPosition` are registered exclusively inside the `btnStartGps` click handler. No location permission prompt fires on page load.
- **Camera (`getUserMedia`):** Camera video capture runs only when the visitor presses **Scan Indoor QR**, requests `{ video: { facingMode: "environment" }, audio: false }`, and releases every track (`t.stop()`) immediately upon code detection, **Reject**, or **Close Camera**.

## 2. Coordinate Privacy & Session Containment

- `sanitize_fix_for_log(fix)` ensures diagnostic status strings report only `pos_status`, `source`, `floor`, `confidence`, and `is_simulated` flags — stripping raw `latitude` / `longitude` coordinates so live visitor positions are never logged to stdout or persistent database tables.
- Live position state lives strictly inside ephemeral browser session state (`st.session_state["phase19_tracker"]`) and is never written to SQLite reports or audit logs.

## 3. Input Validation & Secret Safety

- **Zero Hardcoded Secrets:** `CAMPUS_QR_SIGNING_KEY` is read strictly via `os.environ.get("CAMPUS_QR_SIGNING_KEY", "").strip()` inside `modules/qr_checkpoints.py`.
- **QR Payload Hardening:** `resolve_qr_payload()` rejects arbitrary external `http://`/`https://` URLs, malformed query strings, unknown checkpoint IDs, tampered HMAC signatures (constant-time `hmac.compare_digest`), and unregistered node references.
- **No Unverified Claims:** All synthetic coordinates use `is_simulated=True` + visible `SIMULATED TEST GPS` tagging; all QR plaques carry `PROPOSED_NOT_INSTALLED`; default `CampusGeoreference` stays `UNCALIBRATED` until real surveyor GCPs are provided.
