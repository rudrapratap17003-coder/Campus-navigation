"""Streamlit Custom Bidirectional Bridge for Browser GPS, QR Camera Scanner & Web Speech (Phase 19)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

import streamlit.components.v1 as components

COMPONENT_DIR = Path(__file__).resolve().parent / "components" / "live_sensor_bridge"

_LIVE_SENSOR_COMPONENT = components.declare_component(
    "live_sensor_bridge",
    path=str(COMPONENT_DIR),
)


def render_live_sensor_bridge(
    speech_key: str = "",
    speech_text: str = "",
    speech_kind: str = "info",
    key: str = "phase19_live_sensor_bridge",
) -> Optional[Dict[str, Any]]:
    """Render the explicit-permission GPS / QR Camera / Web Speech interactive component."""
    val = _LIVE_SENSOR_COMPONENT(
        speech_key=speech_key,
        speech_text=speech_text,
        speech_kind=speech_kind,
        default=None,
        key=key,
    )
    return val if isinstance(val, dict) else None
