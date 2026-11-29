"""Live Outdoor GPS, Coordinate Calibration & Route Position Tracking Engine (Phase 19).

Design & Honesty Principles:
- Real browser Geolocation readings preserve exact reported horizontal uncertainty (`accuracy_m`).
- Never silently displays uncalibrated/simulated coordinates as a user's real GPS position.
- Prevents stale GPS updates from overriding newer indoor QR checkpoint confirmations.
- Computes route progress strictly from verified/observed fixes or confirmed waypoints (never a timer).
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

from modules.campus_map import CampusMap

# Standardized Positioning Statuses (Phase 19.1.2)
GPS_CONNECTING = "GPS CONNECTING"
GPS_ACTIVE = "GPS ACTIVE"
GPS_LOW_ACCURACY = "GPS LOW ACCURACY"
GPS_SIGNAL_LOST = "GPS SIGNAL LOST"
PERMISSION_DENIED = "PERMISSION DENIED"
LOCATION_UNAVAILABLE = "LOCATION UNAVAILABLE"
MANUAL_POSITION = "MANUAL POSITION"
QR_CHECKPOINT_CONFIRMED = "QR CHECKPOINT CONFIRMED"
SIMULATED_TEST_GPS = "SIMULATED TEST GPS"

VALID_STATUSES = {
    GPS_CONNECTING,
    GPS_ACTIVE,
    GPS_LOW_ACCURACY,
    GPS_SIGNAL_LOST,
    PERMISSION_DENIED,
    LOCATION_UNAVAILABLE,
    MANUAL_POSITION,
    QR_CHECKPOINT_CONFIRMED,
    SIMULATED_TEST_GPS,
}


def classify_gps_confidence(accuracy_m: Optional[float]) -> str:
    """Classify reported horizontal GPS accuracy conservatively."""
    if accuracy_m is None or not math.isfinite(accuracy_m) or accuracy_m < 0:
        return "UNKNOWN"
    if accuracy_m <= 12.0:
        return "HIGH"
    if accuracy_m <= 30.0:
        return "MODERATE"
    if accuracy_m <= 65.0:
        return "LOW"
    return "UNRELIABLE"


def format_accuracy_honest(accuracy_m: Optional[float]) -> str:
    """Format reported horizontal accuracy without implying false sub-metre precision."""
    if accuracy_m is None or not math.isfinite(accuracy_m) or accuracy_m < 0:
        return "Accuracy unknown"
    if accuracy_m >= 10.0:
        return f"±{int(round(accuracy_m))} m reported"
    return f"±{round(accuracy_m, 1)} m reported"


@dataclass
class PositionFix:
    """Normalized spatial position observation across GPS, QR, or Manual sources."""

    status: str
    source_type: str  # 'gps', 'qr_checkpoint', 'manual', 'simulated_test'
    campus_x: Optional[float] = None
    campus_z: Optional[float] = None
    floor: int = -1
    matched_location_id: Optional[str] = None
    checkpoint_id: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    accuracy_m: Optional[float] = None
    confidence: str = "UNKNOWN"
    timestamp_s: float = field(default_factory=time.time)
    is_live_tracking: bool = False
    is_simulated: bool = False
    disclosure_label: str = ""

    @property
    def accuracy_display(self) -> str:
        """Human-readable honest accuracy string."""
        return format_accuracy_honest(self.accuracy_m)

    def to_public_dict(self) -> Dict[str, Any]:
        """Serialize UI-safe view of current position without internal secrets."""
        return {
            "status": self.status,
            "source_type": self.source_type,
            "campus_x": round(self.campus_x, 2) if self.campus_x is not None else None,
            "campus_z": round(self.campus_z, 2) if self.campus_z is not None else None,
            "floor": self.floor,
            "matched_location_id": self.matched_location_id,
            "checkpoint_id": self.checkpoint_id,
            "latitude": round(self.latitude, 6) if self.latitude is not None else None,
            "longitude": round(self.longitude, 6) if self.longitude is not None else None,
            "accuracy_m": round(self.accuracy_m, 1) if self.accuracy_m is not None else None,
            "accuracy_display": format_accuracy_honest(self.accuracy_m),
            "confidence": self.confidence,
            "timestamp_s": self.timestamp_s,
            "is_live_tracking": self.is_live_tracking,
            "is_simulated": self.is_simulated,
            "disclosure_label": self.disclosure_label,
        }


def sanitize_fix_for_log(fix: Optional[PositionFix]) -> str:
    """Privacy helper: format status metadata for logs WITHOUT exposing raw lat/lon coordinates."""
    if fix is None:
        return "pos=<none>"
    return (
        f"pos_status={fix.status} source={fix.source_type} "
        f"floor={fix.floor} conf={fix.confidence} sim={fix.is_simulated}"
    )


class CampusGeoreference:
    """Explicit affine transform between WGS84 (lat, lon) and campus metric schematic grid (x, z).

    By default `is_calibrated` is False so no unverified geographic coordinates are fabricated.
    """

    def __init__(self) -> None:
        self.is_calibrated: bool = False
        self.is_test_simulation: bool = False
        self.calibration_status: str = (
            "UNCALIBRATED — Surveyed WGS84 Ground Control Points Required for Live GPS Mapping"
        )
        self.ref_lat: float = 0.0
        self.ref_lon: float = 0.0
        self.meters_per_lat: float = 111320.0
        self.meters_per_lon: float = 111320.0
        # 2D affine: campus_x = a*east + b*north + tx; campus_z = c*east + d*north + tz
        self._a: float = 1.0
        self._b: float = 0.0
        self._tx: float = 0.0
        self._c: float = 0.0
        self._d: float = -1.0  # +North maps to -Z (North UP in schematic coords)
        self._tz: float = 0.0
        self.rmse_m: Optional[float] = None
        self.gcp_count: int = 0

    def _latlon_to_local_en(self, lat: float, lon: float) -> Tuple[float, float]:
        east = (lon - self.ref_lon) * self.meters_per_lon
        north = (lat - self.ref_lat) * self.meters_per_lat
        return east, north

    def calibrate_from_gcp_pairs(
        self,
        gcps: Sequence[Dict[str, float]],
        is_test_simulation: bool = False,
    ) -> Dict[str, Any]:
        """Calibrate least-squares 2D affine transform from surveyed GCPs `{lat, lon, x, z}`."""
        if len(gcps) < 3:
            if len(gcps) == 2:
                # 2-point similarity/conformal fit (translation + uniform scale + rotation)
                p0, p1 = gcps[0], gcps[1]
                self.ref_lat = float(p0["lat"])
                self.ref_lon = float(p0["lon"])
                self.meters_per_lat = 111320.0
                self.meters_per_lon = 111320.0 * math.cos(math.radians(self.ref_lat))
                e1, n1 = self._latlon_to_local_en(float(p1["lat"]), float(p1["lon"]))
                dx = float(p1["x"]) - float(p0["x"])
                dz = float(p1["z"]) - float(p0["z"])
                denom = e1 * e1 + n1 * n1
                if denom < 1e-6:
                    raise ValueError("GCP points are too close together to calibrate.")
                # Solve similarity: dx = alpha*e1 - beta*n1, dz = beta*e1 + alpha*n1
                alpha = (dx * e1 + dz * n1) / denom
                beta = (dz * e1 - dx * n1) / denom
                self._a, self._b, self._tx = alpha, -beta, float(p0["x"])
                self._c, self._d, self._tz = beta, alpha, float(p0["z"])
                self.rmse_m = 0.0
            else:
                raise ValueError("Calibration requires at least 2 distinct ground control points.")
        else:
            self.ref_lat = sum(float(p["lat"]) for p in gcps) / len(gcps)
            self.ref_lon = sum(float(p["lon"]) for p in gcps) / len(gcps)
            self.meters_per_lat = 111320.0
            self.meters_per_lon = 111320.0 * math.cos(math.radians(self.ref_lat))

            # Normal equations for 3x3 linear fit (X = [e, n, 1] @ w)
            ens = [self._latlon_to_local_en(float(p["lat"]), float(p["lon"])) for p in gcps]
            xs = [float(p["x"]) for p in gcps]
            zs = [float(p["z"]) for p in gcps]

            wx = _solve_3x3_least_squares(ens, xs)
            wz = _solve_3x3_least_squares(ens, zs)
            self._a, self._b, self._tx = wx
            self._c, self._d, self._tz = wz

            sq_errs = []
            for (e, n), tx, tz in zip(ens, xs, zs):
                px = self._a * e + self._b * n + self._tx
                pz = self._c * e + self._d * n + self._tz
                sq_errs.append((px - tx) ** 2 + (pz - tz) ** 2)
            self.rmse_m = round(math.sqrt(sum(sq_errs) / len(sq_errs)), 3)

        self.gcp_count = len(gcps)
        self.is_calibrated = True
        self.is_test_simulation = bool(is_test_simulation)
        self.calibration_status = (
            "SIMULATED TEST GEOREFERENCE — FOR SOFTWARE TESTING ONLY (NOT SURVEYED CAMPUS GPS)"
            if is_test_simulation
            else f"CALIBRATED ({len(gcps)} GCPs, RMSE={self.rmse_m}m)"
        )
        return {
            "is_calibrated": self.is_calibrated,
            "is_test_simulation": self.is_test_simulation,
            "rmse_m": self.rmse_m,
            "gcp_count": self.gcp_count,
            "status": self.calibration_status,
        }

    def latlon_to_campus(self, lat: float, lon: float) -> Tuple[float, float]:
        """Convert WGS84 lat/lon into campus schematic `(x, z)` metres."""
        if not self.is_calibrated:
            raise ValueError(self.calibration_status)
        e, n = self._latlon_to_local_en(float(lat), float(lon))
        cx = self._a * e + self._b * n + self._tx
        cz = self._c * e + self._d * n + self._tz
        return round(cx, 3), round(cz, 3)

    def campus_to_latlon(self, campus_x: float, campus_z: float) -> Tuple[float, float]:
        """Inverse affine projection from campus schematic `(x, z)` to WGS84 `(lat, lon)`."""
        if not self.is_calibrated:
            raise ValueError(self.calibration_status)
        det = self._a * self._d - self._b * self._c
        if abs(det) < 1e-12:
            raise ValueError("Singular georeference transform.")
        dx = float(campus_x) - self._tx
        dz = float(campus_z) - self._tz
        e = (self._d * dx - self._b * dz) / det
        n = (-self._c * dx + self._a * dz) / det
        lat = self.ref_lat + n / self.meters_per_lat
        lon = self.ref_lon + e / self.meters_per_lon
        return round(lat, 7), round(lon, 7)


def create_test_simulation_georeference() -> CampusGeoreference:
    """Create an explicitly labeled synthetic georeference strictly for automated & browser test harnesses.

    Origin anchor aligns synthetic test coordinates cleanly to FET Courtyard (0, 0),
    Gate (20, 140), and Canteen (65, 20) — explicitly flagged `is_test_simulation=True`.
    """
    ref = CampusGeoreference()
    # Synthetic WGS84 test datum around 12.6410 N, 77.4410 E (NOT surveyed real CAD GCPs)
    base_lat = 12.641000
    base_lon = 77.441000
    m_lat = 111320.0
    m_lon = 111320.0 * math.cos(math.radians(base_lat))
    gcps = [
        {"x": 0.0, "z": 0.0, "lat": base_lat, "lon": base_lon},
        {"x": 20.0, "z": 140.0, "lat": base_lat - 140.0 / m_lat, "lon": base_lon + 20.0 / m_lon},
        {"x": 65.0, "z": 20.0, "lat": base_lat - 20.0 / m_lat, "lon": base_lon + 65.0 / m_lon},
    ]
    ref.calibrate_from_gcp_pairs(gcps, is_test_simulation=True)
    return ref


def _solve_3x3_least_squares(ens: List[Tuple[float, float]], ys: List[float]) -> Tuple[float, float, float]:
    """Solve 3-parameter least squares y = w0*e + w1*n + w2 via Gaussian elimination."""
    m = [[0.0, 0.0, 0.0] for _ in range(3)]
    b = [0.0, 0.0, 0.0]
    for (e, n), y in zip(ens, ys):
        row = (e, n, 1.0)
        for i in range(3):
            b[i] += row[i] * y
            for j in range(3):
                m[i][j] += row[i] * row[j]

    # Augment & Gaussian pivot
    aug = [m[i] + [b[i]] for i in range(3)]
    for col in range(3):
        piv = max(range(col, 3), key=lambda r: abs(aug[r][col]))
        aug[col], aug[piv] = aug[piv], aug[col]
        if abs(aug[col][col]) < 1e-12:
            raise ValueError("Collinear GCP points cannot resolve 2D affine calibration.")
        div = aug[col][col]
        for j in range(col, 4):
            aug[col][j] /= div
        for r in range(3):
            if r != col:
                fac = aug[r][col]
                for j in range(col, 4):
                    aug[r][j] -= fac * aug[col][j]
    return aug[0][3], aug[1][3], aug[2][3]


def validate_gps_reading(
    lat: Any,
    lon: Any,
    accuracy_m: Any,
    timestamp_s: Optional[float] = None,
    now_s: Optional[float] = None,
    max_age_s: float = 30.0,
    low_accuracy_threshold_m: float = 25.0,
    georeference: Optional[CampusGeoreference] = None,
    is_simulated: bool = False,
) -> PositionFix:
    """Validate browser GPS payload conservatively and transform into campus coords if calibrated."""
    curr_t = now_s if now_s is not None else time.time()
    fix_t = float(timestamp_s) if timestamp_s is not None else curr_t

    try:
        f_lat = float(lat)
        f_lon = float(lon)
        f_acc = float(accuracy_m)
    except (TypeError, ValueError):
        return PositionFix(
            status=LOCATION_UNAVAILABLE,
            source_type="gps",
            confidence="UNKNOWN",
            timestamp_s=curr_t,
            disclosure_label="Invalid or non-numeric GPS telemetry received.",
        )

    if (
        not (math.isfinite(f_lat) and math.isfinite(f_lon) and math.isfinite(f_acc))
        or abs(f_lat) > 90.0
        or abs(f_lon) > 180.0
        or f_acc < 0.0
    ):
        return PositionFix(
            status=LOCATION_UNAVAILABLE,
            source_type="gps",
            confidence="UNKNOWN",
            timestamp_s=curr_t,
            disclosure_label="Out-of-range geographic coordinates rejected.",
        )

    age_s = max(0.0, curr_t - fix_t)
    if age_s > max_age_s:
        return PositionFix(
            status=GPS_SIGNAL_LOST,
            source_type="simulated_test" if is_simulated else "gps",
            latitude=f_lat,
            longitude=f_lon,
            accuracy_m=f_acc,
            confidence="LOW",
            timestamp_s=fix_t,
            is_live_tracking=False,
            is_simulated=is_simulated,
            disclosure_label=f"Last GPS update stale ({int(age_s)}s old) — confirm position or scan QR checkpoint.",
        )

    conf = classify_gps_confidence(f_acc)
    cx: Optional[float] = None
    cz: Optional[float] = None
    extra_disclosure = ""
    effective_sim = bool(is_simulated)

    if georeference and georeference.is_calibrated:
        cx, cz = georeference.latlon_to_campus(f_lat, f_lon)
        if georeference.is_test_simulation:
            effective_sim = True
            extra_disclosure = "SIMULATED TEST GPS — NOT REAL SURVEYED HARDWARE"
    else:
        extra_disclosure = (
            "Campus GPS georeference uncalibrated — raw coordinates shown honestly without synthetic map snap."
        )

    if effective_sim:
        status = SIMULATED_TEST_GPS
    elif f_acc > low_accuracy_threshold_m:
        status = GPS_LOW_ACCURACY
    else:
        status = GPS_ACTIVE

    return PositionFix(
        status=status,
        source_type="simulated_test" if effective_sim else "gps",
        campus_x=cx,
        campus_z=cz,
        floor=-1,
        latitude=f_lat,
        longitude=f_lon,
        accuracy_m=f_acc,
        confidence=conf,
        timestamp_s=fix_t,
        is_live_tracking=True,
        is_simulated=effective_sim,
        disclosure_label=extra_disclosure,
    )


def apply_gps_jitter_filter(
    prev_fix: Optional[PositionFix],
    new_fix: PositionFix,
    max_speed_mps: float = 12.0,
) -> PositionFix:
    """Suppress impossible GPS velocity spikes and stationary micro-jitter."""
    if prev_fix is None or new_fix.campus_x is None or new_fix.campus_z is None:
        return new_fix
    if prev_fix.campus_x is None or prev_fix.campus_z is None:
        return new_fix
    if prev_fix.source_type not in ("gps", "simulated_test"):
        return new_fix

    dist = math.hypot(new_fix.campus_x - prev_fix.campus_x, new_fix.campus_z - prev_fix.campus_z)
    dt = max(0.5, abs(new_fix.timestamp_s - prev_fix.timestamp_s))

    # Reject implausible teleport spikes unless confidence improved dramatically
    if dist / dt > max_speed_mps and (new_fix.accuracy_m or 99.0) > 8.0:
        return PositionFix(
            status=prev_fix.status,
            source_type=prev_fix.source_type,
            campus_x=prev_fix.campus_x,
            campus_z=prev_fix.campus_z,
            floor=prev_fix.floor,
            latitude=prev_fix.latitude,
            longitude=prev_fix.longitude,
            accuracy_m=prev_fix.accuracy_m,
            confidence=prev_fix.confidence,
            timestamp_s=new_fix.timestamp_s,
            is_live_tracking=True,
            is_simulated=new_fix.is_simulated,
            disclosure_label="Outlier GPS spike filtered cleanly.",
        )

    # Exponential smoothing proportional to accuracy confidence
    acc = new_fix.accuracy_m or 15.0
    alpha = 0.72 if acc <= 10.0 else (0.45 if acc <= 25.0 else 0.25)
    sx = round(prev_fix.campus_x * (1.0 - alpha) + new_fix.campus_x * alpha, 3)
    sz = round(prev_fix.campus_z * (1.0 - alpha) + new_fix.campus_z * alpha, 3)

    return PositionFix(
        status=new_fix.status,
        source_type=new_fix.source_type,
        campus_x=sx,
        campus_z=sz,
        floor=new_fix.floor,
        latitude=new_fix.latitude,
        longitude=new_fix.longitude,
        accuracy_m=new_fix.accuracy_m,
        confidence=new_fix.confidence,
        timestamp_s=new_fix.timestamp_s,
        is_live_tracking=new_fix.is_live_tracking,
        is_simulated=new_fix.is_simulated,
        disclosure_label=new_fix.disclosure_label,
    )


class PositionTrackerState:
    """Manages active user position across GPS, discrete QR checkpoints, and Manual fallback."""

    def __init__(self) -> None:
        self.active_fix: Optional[PositionFix] = None
        self.gps_permission_state: str = "prompt"  # 'prompt', 'granted', 'denied', 'unavailable', 'stopped'
        self.last_qr_confirmed_at: float = 0.0
        self.recent_manual_ids: List[str] = []

    def update_from_gps(
        self,
        new_fix: PositionFix,
        indoor_hold_window_s: float = 120.0,
    ) -> Tuple[bool, str]:
        """Accept GPS update while blocking older/noisy GPS from overriding newer QR indoor fixes."""
        if (
            self.active_fix is not None
            and self.active_fix.source_type == "qr_checkpoint"
            and new_fix.timestamp_s <= self.last_qr_confirmed_at + indoor_hold_window_s
        ):
            # Preserve newer discrete QR indoor fix against drifting indoor GPS signals
            if new_fix.timestamp_s < self.last_qr_confirmed_at or self.active_fix.floor >= 0:
                return (
                    False,
                    "Preserved QR Checkpoint indoor position; GPS ignored while indoor hold is active.",
                )

        if new_fix.status in (PERMISSION_DENIED, LOCATION_UNAVAILABLE, GPS_SIGNAL_LOST):
            self.gps_permission_state = (
                "denied" if new_fix.status == PERMISSION_DENIED else "unavailable"
            )
            self.active_fix = new_fix
            return True, new_fix.disclosure_label or new_fix.status

        self.gps_permission_state = "granted"
        filtered = apply_gps_jitter_filter(self.active_fix, new_fix)
        self.active_fix = filtered
        return True, "GPS position updated."

    def update_from_qr(self, resolution: Dict[str, Any], now_s: Optional[float] = None) -> PositionFix:
        """Apply confirmed discrete QR checkpoint position fix."""
        if not resolution.get("valid"):
            raise ValueError(resolution.get("error", "Invalid QR checkpoint"))
        cp = resolution["checkpoint"]
        loc = resolution["location"]
        ts = now_s if now_s is not None else time.time()
        self.last_qr_confirmed_at = ts

        fix = PositionFix(
            status=QR_CHECKPOINT_CONFIRMED,
            source_type="qr_checkpoint",
            campus_x=float(loc["x"]),
            campus_z=float(loc["y"]),
            floor=int(loc.get("floor", -1)),
            matched_location_id=str(loc["id"]),
            checkpoint_id=str(cp["checkpoint_id"]),
            accuracy_m=2.0,
            confidence="CONFIRMED_CHECKPOINT",
            timestamp_s=ts,
            is_live_tracking=False,
            is_simulated=False,
            disclosure_label="QR CHECKPOINT CONFIRMED — Discrete confirmation (not continuous indoor tracking).",
        )
        self.active_fix = fix
        return fix

    def update_from_manual(self, location_id: str, campus_map: CampusMap, now_s: Optional[float] = None) -> PositionFix:
        """Apply explicit user-selected manual starting/waypoint position."""
        loc = campus_map.get_location(location_id)
        if loc is None:
            raise ValueError(f"Unknown campus location ID '{location_id}'.")
        ts = now_s if now_s is not None else time.time()
        if location_id in self.recent_manual_ids:
            self.recent_manual_ids.remove(location_id)
        self.recent_manual_ids.insert(0, location_id)
        self.recent_manual_ids = self.recent_manual_ids[:6]

        fix = PositionFix(
            status=MANUAL_POSITION,
            source_type="manual",
            campus_x=float(loc["x"]),
            campus_z=float(loc["y"]),
            floor=int(loc.get("floor", -1)),
            matched_location_id=str(loc["id"]),
            accuracy_m=None,
            confidence="MANUAL_SELECTION",
            timestamp_s=ts,
            is_live_tracking=False,
            is_simulated=False,
            disclosure_label="MANUAL POSITION — NOT LIVE TRACKING",
        )
        self.active_fix = fix
        return fix

    def stop_gps_tracking(self) -> None:
        """Stop live GPS updates cleanly without erasing manual/QR fallback position."""
        self.gps_permission_state = "stopped"
        if self.active_fix and self.active_fix.source_type in ("gps", "simulated_test"):
            self.active_fix = PositionFix(
                status=GPS_SIGNAL_LOST if self.active_fix.campus_x is None else MANUAL_POSITION,
                source_type="manual",
                campus_x=self.active_fix.campus_x,
                campus_z=self.active_fix.campus_z,
                floor=self.active_fix.floor,
                matched_location_id=self.active_fix.matched_location_id,
                accuracy_m=None,
                confidence="MANUAL_SELECTION",
                timestamp_s=time.time(),
                is_live_tracking=False,
                is_simulated=False,
                disclosure_label="GPS tracking stopped by user.",
            )


def _project_point_to_segment(
    px: float,
    pz: float,
    ax: float,
    az: float,
    bx: float,
    bz: float,
) -> Tuple[float, float, float, float]:
    """Return `(proj_x, proj_z, t_clamped, dist_to_segment_m)`."""
    dx = bx - ax
    dz = bz - az
    len_sq = dx * dx + dz * dz
    if len_sq < 1e-8:
        return ax, az, 0.0, math.hypot(px - ax, pz - az)
    t = ((px - ax) * dx + (pz - az) * dz) / len_sq
    t = max(0.0, min(1.0, t))
    qx = ax + t * dx
    qz = az + t * dz
    return qx, qz, t, math.hypot(px - qx, pz - qz)


def evaluate_position_on_route(
    fix: Optional[PositionFix],
    path: Sequence[str],
    campus_map: CampusMap,
    off_route_threshold_m: float = 22.0,
    waypoint_arrival_radius_m: float = 9.0,
    max_accuracy_for_matching_m: float = 45.0,
) -> Dict[str, Any]:
    """Match an observed position fix onto an active route polyline.

    Returns exact observed route progress (`match_state` in
    `'ON_ROUTE' | 'NEAR_WAYPOINT' | 'APPROACHING_DESTINATION' | 'OFF_ROUTE' | 'LOW_CONFIDENCE_HOLD'`).
    """
    if not path or len(path) < 2:
        return {"match_state": "NO_ROUTE", "progress_pct": 0.0, "completed_distance_m": 0.0, "remaining_distance_m": 0.0}

    # Build cumulative segment distances from graph
    seg_dists: List[float] = []
    cum_dists: List[float] = [0.0]
    coords: List[Tuple[float, float, int]] = []
    for nid in path:
        loc = campus_map.get_location(nid) or {}
        coords.append((float(loc.get("x", 0.0)), float(loc.get("y", 0.0)), int(loc.get("floor", -1))))
    for i in range(len(path) - 1):
        edata = campus_map.graph.get_edge_data(path[i], path[i + 1]) or {}
        d = float(edata.get("distance", math.hypot(coords[i + 1][0] - coords[i][0], coords[i + 1][1] - coords[i][1])))
        seg_dists.append(d)
        cum_dists.append(cum_dists[-1] + d)
    total_dist = cum_dists[-1]

    if fix is None:
        return {
            "match_state": "LOW_CONFIDENCE_HOLD",
            "matched_step_index": 0,
            "next_waypoint_id": path[1],
            "completed_distance_m": 0.0,
            "remaining_distance_m": round(total_dist, 1),
            "progress_pct": 0.0,
            "deviation_m": None,
            "reason": "No position fix established yet.",
        }

    if fix.status in (PERMISSION_DENIED, LOCATION_UNAVAILABLE, GPS_SIGNAL_LOST, GPS_CONNECTING):
        return {
            "match_state": "LOW_CONFIDENCE_HOLD",
            "matched_step_index": 0,
            "next_waypoint_id": path[1],
            "completed_distance_m": 0.0,
            "remaining_distance_m": round(total_dist, 1),
            "progress_pct": 0.0,
            "deviation_m": None,
            "reason": f"Position signal state '{fix.status}' is insufficient for live progress matching.",
        }

    # Discrete QR / Manual confirmation matching by exact node ID
    if fix.matched_location_id and fix.matched_location_id in path:
        idx = list(path).index(fix.matched_location_id)
        completed = cum_dists[idx]
        remaining = max(0.0, total_dist - completed)
        pct = (completed / total_dist * 100.0) if total_dist > 0 else 100.0
        is_dest = idx == len(path) - 1
        return {
            "match_state": "APPROACHING_DESTINATION" if is_dest else "NEAR_WAYPOINT",
            "matched_step_index": min(idx, len(path) - 2) if not is_dest else len(path) - 1,
            "matched_node_id": path[idx],
            "next_waypoint_id": path[idx] if is_dest else path[idx + 1],
            "completed_distance_m": round(completed, 1),
            "remaining_distance_m": round(remaining, 1),
            "progress_pct": round(pct, 1),
            "deviation_m": 0.0,
            "arrived": is_dest,
            "reason": f"Confirmed at registered node '{path[idx]}'.",
        }

    if (
        fix.accuracy_m is not None
        and fix.accuracy_m > max_accuracy_for_matching_m
    ) or fix.campus_x is None or fix.campus_z is None:
        return {
            "match_state": "LOW_CONFIDENCE_HOLD",
            "matched_step_index": 0,
            "next_waypoint_id": path[1],
            "completed_distance_m": 0.0,
            "remaining_distance_m": round(total_dist, 1),
            "progress_pct": 0.0,
            "deviation_m": None,
            "reason": (
                "GPS horizontal uncertainty exceeds matching threshold or coordinates unavailable; "
                "confirm location manually or via QR checkpoint."
            ),
        }

    # Geometric projection onto matching-floor segments (prefer same floor, else global)
    px, pz, pfloor = float(fix.campus_x), float(fix.campus_z), int(fix.floor)
    best_seg = None
    best_dist = 1e9
    best_t = 0.0

    for i in range(len(path) - 1):
        ax, az, afl = coords[i]
        bx, bz, bfl = coords[i + 1]
        if pfloor != -99 and pfloor not in (afl, bfl):
            continue
        _qx, _qz, t_val, d_seg = _project_point_to_segment(px, pz, ax, az, bx, bz)
        if d_seg < best_dist:
            best_dist = d_seg
            best_seg = i
            best_t = t_val

    if best_seg is None:
        # Floor mismatch check (e.g., user confirmed indoors on another floor NOT on path -> off-route)
        return {
            "match_state": "OFF_ROUTE",
            "matched_step_index": 0,
            "next_waypoint_id": path[1],
            "completed_distance_m": 0.0,
            "remaining_distance_m": round(total_dist, 1),
            "progress_pct": 0.0,
            "deviation_m": round(off_route_threshold_m + 5.0, 1),
            "reason": f"User position (Floor {pfloor}) does not align with active route segments.",
        }

    completed = cum_dists[best_seg] + seg_dists[best_seg] * best_t
    remaining = max(0.0, total_dist - completed)
    pct = (completed / total_dist * 100.0) if total_dist > 0 else 100.0
    dest_dist = math.hypot(px - coords[-1][0], pz - coords[-1][1])
    next_idx = min(len(path) - 1, best_seg + 1)
    next_wp_dist = math.hypot(px - coords[next_idx][0], pz - coords[next_idx][1])

    # Account honestly for accuracy buffer before declaring off-route
    effective_thresh = off_route_threshold_m + min(15.0, (fix.accuracy_m or 0.0) * 0.35)
    if best_dist > effective_thresh:
        match_state = "OFF_ROUTE"
        reason = f"Measured position is {best_dist:.1f} m away from planned route corridor."
    elif dest_dist <= waypoint_arrival_radius_m and (pfloor == coords[-1][2]):
        match_state = "APPROACHING_DESTINATION"
        reason = f"Within {dest_dist:.1f} m of destination."
    elif next_wp_dist <= waypoint_arrival_radius_m:
        match_state = "NEAR_WAYPOINT"
        reason = f"Near upcoming waypoint '{path[next_idx]}' ({next_wp_dist:.1f} m)."
    else:
        match_state = "ON_ROUTE"
        reason = f"Tracking along segment {best_seg + 1} (offset {best_dist:.1f} m)."

    return {
        "match_state": match_state,
        "matched_step_index": best_seg,
        "next_waypoint_id": path[next_idx],
        "next_waypoint_distance_m": round(next_wp_dist, 1),
        "destination_distance_m": round(dest_dist, 1),
        "completed_distance_m": round(completed, 1),
        "remaining_distance_m": round(remaining, 1),
        "progress_pct": round(pct, 1),
        "deviation_m": round(best_dist, 1),
        "arrived": dest_dist <= max(4.5, waypoint_arrival_radius_m * 0.5) and pfloor == coords[-1][2],
        "reason": reason,
    }
