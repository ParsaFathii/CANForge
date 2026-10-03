# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Virtual diagnostic services (identify / read_data / read_dtc / clear).

Everything here is fully simulated for education: DTC codes start with ``CF``,
VINs start with ``CFSIM``. Static data comes from the bundled
``data/diagnostics_demo.json``; dynamic DIDs (0x2101 EngineRPM,
0x2102 VehicleSpeed) are derived from the last decoded simulation frames.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..engine.base import Frame
from .signal_db import SignalDatabase

STATIC_DID_VALUES = {
    0xF190: ("synthetic_vin", "VIN (synthetic)"),
    0xF195: ("part_number", "part number"),
    0xF197: ("serial_number", "serial number"),
}


class DiagnosticsError(ValueError):
    """Semantic diagnostics failure (unknown ECU/DID -> HTTP 400)."""


def _format_number(value: float) -> str:
    """Deterministic numeric rendering: up to 2 decimals, no trailing zeros."""
    rounded = round(value, 2)
    if rounded == int(rounded):
        return str(int(rounded))
    return f"{rounded:.2f}"


def parse_did(did: str | int) -> int:
    """Parse a DID given as int or hex string ('0xF190' or 'F190')."""
    if isinstance(did, int) and not isinstance(did, bool):
        if not 0 <= did <= 0xFFFF:
            raise DiagnosticsError(f"invalid DID value: {did}")
        return did
    text = str(did).strip()
    try:
        value = int(text, 16) if text.lower().startswith("0x") else int(text, 16)
    except ValueError as exc:
        raise DiagnosticsError(f"invalid DID: {did!r} (expected hex like '0xF190')") from exc
    if not 0 <= value <= 0xFFFF:
        raise DiagnosticsError(f"invalid DID value: {text!r}")
    return value


class DiagnosticsService:
    """Per-ECU virtual diagnostics state and services."""

    def __init__(self, data_path: str | Path, signal_db: SignalDatabase) -> None:
        """Load the bundled demo diagnostics data and wire dynamic DIDs."""
        self._signal_db = signal_db
        path = Path(data_path)
        if not path.is_file():
            raise DiagnosticsError(f"diagnostics data file not found: {path}")
        raw = json.loads(path.read_text(encoding="utf-8"))
        self._static: dict[str, dict[str, str]] = {}
        self._dtc_catalog: dict[str, list[dict[str, str]]] = {}
        for ecu_name, info in raw.get("ecus", {}).items():
            self._static[ecu_name] = {
                "ecu_name": ecu_name,
                "part_number": str(info["part_number"]),
                "serial_number": str(info["serial_number"]),
                "synthetic_vin": str(info["synthetic_vin"]),
            }
            self._dtc_catalog[ecu_name] = [dict(dtc) for dtc in info.get("dtcs", [])]

        # dynamic DID -> (ecu, did_int, signal_name, can_id, unit)
        self._dynamic: dict[tuple[str, int], tuple[str, int, str]] = {}
        self._dynamic_by_can_id: dict[int, tuple[str, str]] = {}  # can_id -> (ecu, signal)
        for ecu_name, dids in raw.get("dynamic_dids", {}).items():
            for did_key, spec in dids.items():
                did_int = parse_did(did_key)
                self._dynamic[(ecu_name, did_int)] = (
                    str(spec["signal"]),
                    int(spec["can_id"]),
                    str(spec["unit"]),
                )
                self._dynamic_by_can_id[int(spec["can_id"])] = (ecu_name, str(spec["signal"]))

        self._dtc_state: dict[str, list[dict[str, str]]] = {}
        self.reset_dtcs()
        self._last_dynamic_values: dict[int, float] = {}  # can_id -> physical value

    # -- state ----------------------------------------------------------------

    def reset_dtcs(self) -> None:
        """Restore the demo DTC state (each simulation start does this)."""
        self._dtc_state = {
            ecu: [dict(dtc) for dtc in dtcs] for ecu, dtcs in self._dtc_catalog.items()
        }

    def _require_ecu(self, ecu: str) -> None:
        if ecu not in self._static:
            known = ", ".join(sorted(self._static))
            raise DiagnosticsError(f"unknown ECU: {ecu!r} (known: {known})")

    # -- frame feed for dynamic DIDs --------------------------------------------

    def on_frame(self, frame: Frame, bus: str) -> None:
        """Track the last physical value of dynamic-DID signals."""
        entry = self._dynamic_by_can_id.get(frame.can_id)
        if entry is None:
            return
        _ecu, signal_name = entry
        try:
            decoded = self._signal_db.decode(frame.can_id, list(frame.data[: frame.dlc]))
        except KeyError:
            return
        for signal in decoded.signals:
            if signal.name == signal_name:
                self._last_dynamic_values[frame.can_id] = signal.physical_value

    # -- services ------------------------------------------------------------------

    def identify(self, ecu: str) -> dict[str, str]:
        """identify: static identity block of the ECU."""
        self._require_ecu(ecu)
        return dict(self._static[ecu])

    def read_data(self, ecu: str, did: str | int) -> tuple[str, str, str]:
        """read_data: return (did, value, unit) for a supported DID."""
        self._require_ecu(ecu)
        did_int = parse_did(did)
        canonical = f"0x{did_int:X}"

        static = STATIC_DID_VALUES.get(did_int)
        if static is not None:
            field, _label = static
            return canonical, self._static[ecu][field], ""

        dynamic = self._dynamic.get((ecu, did_int))
        if dynamic is not None:
            signal_name, can_id, unit = dynamic
            value = self._last_dynamic_values.get(can_id)
            rendered = _format_number(value) if value is not None else "0"
            return canonical, rendered, unit

        supported = sorted(
            {f"0x{d:X}" for (_e, d) in self._dynamic if _e == ecu}
            | {f"0x{d:X}" for d in STATIC_DID_VALUES}
        )
        raise DiagnosticsError(
            f"unknown DID {canonical} for ECU {ecu!r} (supported: {', '.join(supported)})"
        )

    def read_dtc(self, ecu: str) -> list[dict[str, str]]:
        """read_dtc: the currently stored (simulated) DTCs."""
        self._require_ecu(ecu)
        return [dict(dtc) for dtc in self._dtc_state.get(ecu, [])]

    def clear(self, ecu: str) -> tuple[int, int]:
        """clear: remove all stored DTCs; return (cleared, remaining)."""
        self._require_ecu(ecu)
        cleared = len(self._dtc_state.get(ecu, []))
        self._dtc_state[ecu] = []
        return cleared, 0
