"""QR-Code Checkpoint Registry, Pure-Python QR Matrix Generator & Secure Resolver (Phase 19).

Notes on honesty & security:
- Checkpoints are linked strictly to registered campus node IDs in `data/campus/campus_checkpoints.json`.
- Initial checkpoints carry `installation_status: "PROPOSED_NOT_INSTALLED"` unless physically audited.
- No secret signing keys are stored in source code or encoded inside QR payloads; optional HMAC verification
  reads strictly from `os.environ.get("CAMPUS_QR_SIGNING_KEY")`.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import html as html_lib
from io import BytesIO
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image

from modules.campus_map import CampusMap

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CHECKPOINTS_FILE = PROJECT_ROOT / "data" / "campus" / "campus_checkpoints.json"

# Standard GF(256) tables for ISO/IEC 18004 QR Reed-Solomon ECC (primitive polynomial 0x11D)
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x_val = 1
for _i in range(255):
    _GF_EXP[_i] = _x_val
    _GF_LOG[_x_val] = _i
    _x_val <<= 1
    if _x_val & 0x100:
        _x_val ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]

# Version table for Byte-mode Error Correction Level M:
# (version, size, total_data_codewords, ec_per_block, alignment_centers)
_QR_VER_TABLE_M: Tuple[Tuple[int, int, int, int, Tuple[int, ...]], ...] = (
    (1, 21, 16, 10, ()),
    (2, 25, 28, 16, (6, 18)),
    (3, 29, 44, 26, (6, 22)),
    (4, 33, 64, 36, (6, 26)),  # Note: V4-M uses 2 blocks of 32 data + 18 EC each in spec, handled cleanly below
)


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator_poly(nsym: int) -> List[int]:
    poly = [1]
    for i in range(nsym):
        nxt = [0] * (len(poly) + 1)
        root = _GF_EXP[i]
        for idx, coeff in enumerate(poly):
            nxt[idx] ^= coeff
            nxt[idx + 1] ^= _gf_mul(coeff, root)
        poly = nxt
    return poly


def _rs_encode(data: List[int], nsym: int) -> List[int]:
    gen = _rs_generator_poly(nsym)
    res = list(data) + [0] * nsym
    for i in range(len(data)):
        coef = res[i]
        if coef != 0:
            for j in range(1, len(gen)):
                res[i + j] ^= _gf_mul(gen[j], coef)
    return res[len(data):]


def _bch_format_bits(ecc_bits: int, mask_id: int) -> int:
    fmt = ((ecc_bits & 0x3) << 3) | (mask_id & 0x7)
    d = fmt << 10
    poly = 0x537
    for i in range(14, 9, -1):
        if (d >> i) & 1:
            d ^= poly << (i - 10)
    return ((fmt << 10) | d) ^ 0x5412


def encode_qr_matrix(text: str) -> List[List[int]]:
    """Generate a valid ISO/IEC 18004 Byte-mode QR matrix (Version 1-3 Level M) using pure Python."""
    raw = text.encode("utf-8")
    # Pick smallest version (1-3 single-block Level M up to 42 payload bytes)
    chosen = None
    for ver, sz, data_cw, ec_cw, align in _QR_VER_TABLE_M[:3]:
        # 4-bit mode + 8-bit count + payload bytes + 4-bit terminator
        if len(raw) + 2 <= data_cw:
            chosen = (ver, sz, data_cw, ec_cw, align)
            break
    if chosen is None:
        raise ValueError(f"QR payload too long ({len(raw)} bytes); max supported token payload is 42 bytes.")

    _ver, size, data_cw, ec_cw, align_centers = chosen

    # Build bitstream: Byte mode (0100), 8-bit length, payload, 4-bit terminator
    bits: List[int] = [0, 1, 0, 0]
    for sh in range(7, -1, -1):
        bits.append((len(raw) >> sh) & 1)
    for byte_val in raw:
        for sh in range(7, -1, -1):
            bits.append((byte_val >> sh) & 1)
    term_len = min(4, data_cw * 8 - len(bits))
    bits.extend([0] * term_len)
    while len(bits) % 8 != 0:
        bits.append(0)

    codewords: List[int] = []
    for i in range(0, len(bits), 8):
        b = 0
        for j in range(8):
            b = (b << 1) | bits[i + j]
        codewords.append(b)
    pad_bytes = (0xEC, 0x11)
    pad_i = 0
    while len(codewords) < data_cw:
        codewords.append(pad_bytes[pad_i % 2])
        pad_i += 1

    ec_bytes = _rs_encode(codewords, ec_cw)
    all_cw = codewords + ec_bytes
    stream_bits: List[int] = []
    for cw in all_cw:
        for sh in range(7, -1, -1):
            stream_bits.append((cw >> sh) & 1)

    grid: List[List[Optional[int]]] = [[None] * size for _ in range(size)]
    reserved: List[List[bool]] = [[False] * size for _ in range(size)]

    def place_finder(r0: int, c0: int) -> None:
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = r0 + dr, c0 + dc
                if not (0 <= r < size and 0 <= c < size):
                    continue
                reserved[r][c] = True
                if 0 <= dr <= 6 and 0 <= dc <= 6:
                    dark = (
                        dr in (0, 6)
                        or dc in (0, 6)
                        or (2 <= dr <= 4 and 2 <= dc <= 4)
                    )
                    grid[r][c] = 1 if dark else 0
                else:
                    grid[r][c] = 0

    place_finder(0, 0)
    place_finder(0, size - 7)
    place_finder(size - 7, 0)

    # Alignment patterns
    for ar in align_centers:
        for ac in align_centers:
            if (ar < 8 and ac < 8) or (ar < 8 and ac >= size - 8) or (ar >= size - 8 and ac < 8):
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    r, c = ar + dr, ac + dc
                    reserved[r][c] = True
                    grid[r][c] = 1 if (abs(dr) == 2 or abs(dc) == 2 or (dr == 0 and dc == 0)) else 0

    # Timing strips
    for i in range(8, size - 8):
        val = 1 if i % 2 == 0 else 0
        if not reserved[6][i]:
            grid[6][i] = val
            reserved[6][i] = True
        if not reserved[i][6]:
            grid[i][6] = val
            reserved[i][6] = True

    # Dark module & format placeholders
    grid[size - 8][8] = 1
    reserved[size - 8][8] = True
    for i in range(9):
        if i != 6:
            reserved[8][i] = True
            reserved[i][8] = True
    for i in range(8):
        reserved[8][size - 1 - i] = True
        reserved[size - 1 - i][8] = True

    # Place data bits zig-zag bottom-to-top
    bit_idx = 0
    up = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if up else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not reserved[r][c]:
                    b = stream_bits[bit_idx] if bit_idx < len(stream_bits) else 0
                    bit_idx += 1
                    grid[r][c] = b
        col -= 2
        up = not up

    def apply_mask_and_score(mask_id: int) -> Tuple[int, List[List[int]]]:
        mgrid = [[0] * size for _ in range(size)]
        for r in range(size):
            for c in range(size):
                v = grid[r][c] or 0
                if not reserved[r][c]:
                    invert = False
                    if mask_id == 0:
                        invert = (r + c) % 2 == 0
                    elif mask_id == 1:
                        invert = r % 2 == 0
                    elif mask_id == 2:
                        invert = c % 3 == 0
                    elif mask_id == 3:
                        invert = (r + c) % 3 == 0
                    elif mask_id == 4:
                        invert = (r // 2 + c // 3) % 2 == 0
                    elif mask_id == 5:
                        invert = ((r * c) % 2 + (r * c) % 3) == 0
                    elif mask_id == 6:
                        invert = ((r * c) % 2 + (r * c) % 3) % 2 == 0
                    else:
                        invert = ((r + c) % 2 + (r * c) % 3) % 2 == 0
                    if invert:
                        v ^= 1
                mgrid[r][c] = v

        # Format bits (Level M = 00 -> ecc_bits = 0)
        fval = _bch_format_bits(0, mask_id)
        for i in range(6):
            bit = (fval >> (14 - i)) & 1
            mgrid[8][i] = bit
            mgrid[size - 1 - i][8] = bit
        mgrid[8][7] = (fval >> 8) & 1
        mgrid[8][8] = (fval >> 7) & 1
        mgrid[7][8] = (fval >> 6) & 1
        mgrid[size - 7][8] = (fval >> 8) & 1
        for i in range(6):
            bit = (fval >> (5 - i)) & 1
            mgrid[5 - i][8] = bit
            mgrid[8][size - 6 + i] = bit
        mgrid[8][size - 7] = (fval >> 7) & 1
        mgrid[8][size - 8] = (fval >> 8) & 1

        # Rule 1 + balance score for mask selection
        penalty = 0
        dark_count = sum(sum(row) for row in mgrid)
        total = size * size
        penalty += int(abs((dark_count * 100 / total) - 50) // 5) * 10
        for row in mgrid:
            run = 1
            for j in range(1, size):
                if row[j] == row[j - 1]:
                    run += 1
                    if run == 5:
                        penalty += 3
                    elif run > 5:
                        penalty += 1
                else:
                    run = 1
        return penalty, mgrid

    best_score = 10**9
    best_matrix: List[List[int]] = []
    for mid in range(8):
        sc, candidate = apply_mask_and_score(mid)
        if sc < best_score:
            best_score = sc
            best_matrix = candidate
    return best_matrix


def render_qr_png_bytes(payload: str, scale: int = 8, quiet_zone: int = 4) -> bytes:
    """Render pure-Python QR matrix to high-contrast PNG bytes via Pillow."""
    mat = encode_qr_matrix(payload)
    sz = len(mat)
    full = sz + 2 * quiet_zone
    img = Image.new("RGB", (full, full), color=(255, 255, 255))
    px = img.load()
    for r in range(sz):
        for c in range(sz):
            if mat[r][c]:
                px[c + quiet_zone, r + quiet_zone] = (7, 19, 15)
    resized = img.resize((full * scale, full * scale), Image.Resampling.NEAREST)
    buf = BytesIO()
    resized.save(buf, format="PNG")
    return buf.getvalue()


def render_qr_svg(payload: str, box_size: int = 8, quiet_zone: int = 4) -> str:
    """Render pure-Python QR matrix as a crisp inline SVG vector image."""
    mat = encode_qr_matrix(payload)
    sz = len(mat)
    full = (sz + 2 * quiet_zone) * box_size
    rects: List[str] = []
    for r in range(sz):
        for c in range(sz):
            if mat[r][c]:
                x = (c + quiet_zone) * box_size
                y = (r + quiet_zone) * box_size
                rects.append(f'<rect x="{x}" y="{y}" width="{box_size}" height="{box_size}" fill="#07130F"/>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {full} {full}" '
        f'width="{full}" height="{full}" shape-rendering="crispEdges">'
        f'<rect width="{full}" height="{full}" fill="#FFFFFF"/>'
        f'{"".join(rects)}</svg>'
    )


def _get_optional_signing_key() -> Optional[bytes]:
    """Read optional HMAC signing secret strictly from environment variable."""
    val = os.environ.get("CAMPUS_QR_SIGNING_KEY", "").strip()
    return val.encode("utf-8") if val else None


def sign_qr_token(qr_token: str) -> str:
    """Return signed payload (`token|sig12`) if env secret exists, else bare validated token."""
    key = _get_optional_signing_key()
    if not key:
        return qr_token
    sig = hmac.new(key, qr_token.encode("utf-8"), hashlib.sha256).hexdigest()[:12]
    return f"{qr_token}|{sig}"


def verify_qr_token_signature(raw_token: str) -> Tuple[bool, str]:
    """Extract base token and verify optional HMAC signature if signing key is configured."""
    clean = str(raw_token or "").strip()
    if "|" in clean:
        base_tok, sig = clean.split("|", 1)
        key = _get_optional_signing_key()
        if key:
            expected = hmac.new(key, base_tok.encode("utf-8"), hashlib.sha256).hexdigest()[:12]
            if not hmac.compare_digest(sig, expected):
                return False, ""
        return True, base_tok
    return True, clean


def load_campus_checkpoints(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Load registered indoor/outdoor campus QR checkpoints."""
    target = path or CHECKPOINTS_FILE
    with open(target, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    return list(data.get("checkpoints", []))


def validate_checkpoints_against_map(
    campus_map: CampusMap,
    checkpoints: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Verify every registered checkpoint references a valid campus graph location."""
    cps = checkpoints if checkpoints is not None else load_campus_checkpoints()
    invalid: List[str] = []
    seen_ids = set()
    seen_tokens = set()

    for cp in cps:
        cid = str(cp.get("checkpoint_id", ""))
        tok = str(cp.get("qr_token", ""))
        lid = str(cp.get("location_id", ""))
        if not cid or cid in seen_ids:
            invalid.append(f"Duplicate/empty checkpoint_id: {cid}")
        seen_ids.add(cid)
        if not tok or tok in seen_tokens:
            invalid.append(f"Duplicate/empty qr_token: {tok}")
        seen_tokens.add(tok)
        if campus_map.get_location(lid) is None:
            invalid.append(f"{cid}: unregistered location_id '{lid}'")

    return {
        "valid": len(invalid) == 0,
        "count": len(cps),
        "errors": invalid,
    }


def resolve_qr_payload(
    raw_input: str,
    campus_map: CampusMap,
    checkpoints: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Securely resolve scanned or entered QR payload against registered checkpoints only.

    Rejects arbitrary URL parameters, unknown checkpoint tokens, or unregistered locations.
    """
    raw = str(raw_input or "").strip()
    if not raw:
        return {"valid": False, "error": "Empty QR payload.", "checkpoint": None}

    # Block untrusted URL query parameter spoofing unless explicitly carrying a registered token
    candidate = raw
    if "checkpoint=" in raw:
        # Extract strictly candidate query value for validation against registered list
        part = raw.split("checkpoint=", 1)[1].split("&", 1)[0].strip()
        candidate = part
    elif raw.lower().startswith("http://") or raw.lower().startswith("https://"):
        return {
            "valid": False,
            "error": "Untrusted URL without registered checkpoint identifier.",
            "checkpoint": None,
        }

    sig_ok, base_token = verify_qr_token_signature(candidate)
    if not sig_ok:
        return {"valid": False, "error": "QR checkpoint cryptographic signature mismatch.", "checkpoint": None}

    cps = checkpoints if checkpoints is not None else load_campus_checkpoints()
    norm = base_token.upper()
    matched: Optional[Dict[str, Any]] = None
    for cp in cps:
        cid = str(cp.get("checkpoint_id", "")).upper()
        tok = str(cp.get("qr_token", "")).upper()
        if norm in (cid, tok):
            matched = dict(cp)
            break

    if not matched:
        return {
            "valid": False,
            "error": f"Unregistered checkpoint identifier '{base_token}'. Only verified campus checkpoints are accepted.",
            "checkpoint": None,
        }

    loc = campus_map.get_location(matched["location_id"])
    if loc is None:
        return {
            "valid": False,
            "error": f"Checkpoint '{matched['checkpoint_id']}' references missing location '{matched['location_id']}'.",
            "checkpoint": None,
        }

    return {
        "valid": True,
        "checkpoint": matched,
        "location": loc,
        "status_label": "QR CHECKPOINT CONFIRMED",
        "tracking_note": "Discrete checkpoint confirmation only — continuous indoor tracking is unavailable.",
    }


def render_printable_checkpoint_card(checkpoint: Dict[str, Any]) -> str:
    """Generate a self-contained printable HTML checkpoint label card with embedded QR SVG."""
    token = sign_qr_token(str(checkpoint.get("qr_token", "")))
    svg = render_qr_svg(token, box_size=6, quiet_zone=3)
    b64_svg = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    floor_val = int(checkpoint.get("floor", -1))
    floor_lbl = "Outdoor Campus" if floor_val == -1 else f"Floor {floor_val}"
    name_esc = html_lib.escape(str(checkpoint.get("name", "")))
    cid_esc = html_lib.escape(str(checkpoint.get("checkpoint_id", "")))
    loc_esc = html_lib.escape(str(checkpoint.get("location_id", "")))
    bld_esc = html_lib.escape(str(checkpoint.get("building_id") or "Campus Grounds"))
    inst_esc = html_lib.escape(str(checkpoint.get("installation_status", "PROPOSED_NOT_INSTALLED")))
    place_esc = html_lib.escape(str(checkpoint.get("placement_description", "")))

    return f"""
    <div style="background:#FFFFFF; color:#07130F; border:2px solid #16A36A; border-radius:12px; padding:14px; width:270px; font-family:system-ui,sans-serif; box-shadow:0 4px 12px rgba(0,0,0,0.18);">
      <div style="font-size:10px; font-weight:800; color:#16A36A; letter-spacing:0.6px; text-transform:uppercase;">Accessible Campus Navigator · Checkpoint</div>
      <div style="font-size:14px; font-weight:800; margin:4px 0 6px 0; color:#07130F;">{name_esc}</div>
      <div style="text-align:center; margin:8px 0;">
        <img src="data:image/svg+xml;base64,{b64_svg}" alt="QR Code {cid_esc}" style="width:170px; height:170px; border:1px solid #CBD5E1; border-radius:6px;"/>
      </div>
      <div style="font-size:11px; line-height:1.45; color:#1E293B;">
        <b>Building:</b> {bld_esc} · <b>Level:</b> {floor_lbl}<br/>
        <b>Checkpoint ID:</b> <code>{cid_esc}</code><br/>
        <b>Node ID:</b> <code>{loc_esc}</code><br/>
        <b>Status:</b> <span style="color:#B45309; font-weight:700;">{inst_esc}</span><br/>
        <span style="color:#475569; font-size:10px;">{place_esc}</span>
      </div>
    </div>
    """
