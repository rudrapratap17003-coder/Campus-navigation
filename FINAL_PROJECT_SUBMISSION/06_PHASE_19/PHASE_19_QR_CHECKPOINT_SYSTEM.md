# Phase 19 Report — Indoor QR Checkpoint Registry, Encoder & Scanner

**Project:** Accessible Campus Navigator — JAIN Global Campus  
**Module & Data Coverage:** [`data/campus/campus_checkpoints.json`](../../data/campus/campus_checkpoints.json), [`modules/qr_checkpoints.py`](../../modules/qr_checkpoints.py), [`modules/components/live_sensor_bridge/index.html`](../../modules/components/live_sensor_bridge/index.html)

---

## 1. Registered Campus Checkpoint Dataset

- All `12` checkpoints in `data/campus/campus_checkpoints.json` bind strictly to verified nodes within the `88`-node expanded JAIN Global Campus graph (`OUT_GATE_MAIN`, `OUT_FET_FRONT_PORTICO`, `OUT_FET_WEST_RAMP`, `FET_G_ENTRANCE_FOYER`, `FET_0F_ELEVATOR`, `FET_1F_CONCOURSE`–`FET_4F_CONCOURSE`, `OUT_DINING_COMPLEX`, and `OUT_HOSTEL_BLOCKS`).
- Every entry explicitly carries `"installation_status": "PROPOSED_NOT_INSTALLED"`. No documentation or UI element claims physical wall plaques have been installed yet.
- `validate_checkpoints_against_map()` verifies node existence, floor alignment, token uniqueness, and installation status flag integrity.

## 2. Pure-Python ISO/IEC 18004 QR Generation & Printable Signage

- **Zero External QR Dependency (`encode_qr_matrix`, `render_qr_png_bytes`, `render_qr_svg`):** Implements Byte-mode Version 1–3 Level M QR encoding directly in Python using GF(256) Reed-Solomon parity computation, mask pattern evaluation, format info BCH coding, `Pillow` PNG export, and standalone SVG rendering.
- **Printable Checkpoint Kit (`render_printable_checkpoint_card`):** Renders printable high-contrast cards with embedded base64 QR SVG, Building, Floor, Checkpoint ID, Target Node ID, Placement Hint, and explicit `PROPOSED_NOT_INSTALLED` status inside [`pages/live_navigation.py`](../../pages/live_navigation.py), alongside one-click PNG export.

## 3. Security, Confirmation Flow & Browser Fallbacks

- **Spoof & Injection Blocking (`resolve_qr_payload`):** Rejects empty strings, unregistered tokens, missing graph node references, and untrusted external `http://` / `https://` URLs.
- **Environment-Only Optional HMAC Signing (`sign_qr_token`, `verify_qr_token_signature`):** If `CAMPUS_QR_SIGNING_KEY` is configured in environment variables (`os.environ`), tokens carry an HMAC-SHA256 digest suffix verified via `hmac.compare_digest` — with zero hardcoded secrets in source code.
- **Camera Scanner Lifecycle & Fallbacks:** Uses `navigator.mediaDevices.getUserMedia` + `BarcodeDetector` when pressed (`Scan Indoor QR`), pauses with explicit `✅ Confirm Position` / `✕ Reject` review before locking `QR CHECKPOINT CONFIRMED`, releases all `MediaStream` video tracks (`t.stop()`) immediately upon detection/close/rejection, and offers direct **Verify Code** manual token entry when camera/BarcodeDetector is unavailable.
- **Honest Indoor Positioning Disclosure:** All QR confirmations display *"Discrete checkpoint confirmation only — continuous indoor tracking is unavailable."*
