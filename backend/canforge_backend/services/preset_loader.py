# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Preset loader: virtual buses + ECUs definition files (e.g. demo_vehicle.json)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from ..engine.base import PeriodicMessage
from ..engine.patterns import PATTERNS


class PresetError(ValueError):
    """Raised when a preset file is missing or structurally invalid."""


@dataclass(frozen=True, slots=True)
class Preset:
    """A validated simulation preset."""

    name: str
    buses: tuple[tuple[str, int], ...]  # (name, bitrate)
    # (name, bus, base_can_id, periodic messages)
    ecus: tuple[tuple[str, str, int, tuple[PeriodicMessage, ...]], ...]


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise PresetError(message)


def load_preset(path: str | Path) -> Preset:
    """Load and validate a preset JSON file."""
    file_path = Path(path)
    if not file_path.is_file():
        raise PresetError(f"preset file not found: {file_path}")
    try:
        raw = json.loads(file_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise PresetError(f"preset file {file_path} is not valid JSON: {exc}") from exc

    _require(isinstance(raw, dict), f"preset {file_path}: top level must be an object")
    _require(
        isinstance(raw.get("buses"), list) and raw["buses"],
        f"preset {file_path}: 'buses' must be a non-empty list",
    )
    _require(isinstance(raw.get("ecus"), list), f"preset {file_path}: 'ecus' must be a list")

    buses: list[tuple[str, int]] = []
    seen_buses: set[str] = set()
    for entry in raw["buses"]:
        _require(isinstance(entry, dict), f"preset {file_path}: bus entries must be objects")
        name = entry.get("name")
        bitrate = entry.get("bitrate")
        _require(
            isinstance(name, str) and name,
            f"preset {file_path}: bus 'name' must be a non-empty string",
        )
        _require(
            isinstance(bitrate, int) and 1 <= bitrate <= 8_000_000,
            f"bus {name!r}: invalid bitrate {bitrate}",
        )
        _require(name not in seen_buses, f"preset {file_path}: duplicate bus name {name!r}")
        seen_buses.add(name)
        buses.append((name, bitrate))

    ecus: list[tuple[str, str, int, tuple[PeriodicMessage, ...]]] = []
    seen_ecus: set[str] = set()
    for entry in raw["ecus"]:
        _require(isinstance(entry, dict), f"preset {file_path}: ECU entries must be objects")
        name = entry.get("name")
        bus = entry.get("bus")
        base = entry.get("base_can_id")
        _require(
            isinstance(name, str) and name,
            f"preset {file_path}: ECU 'name' must be a non-empty string",
        )
        _require(isinstance(bus, str) and bus in seen_buses, f"ECU {name!r}: unknown bus {bus!r}")
        _require(
            isinstance(base, int) and 0 <= base <= 0x1FFFFFFF,
            f"ECU {name!r}: invalid base_can_id {base}",
        )
        _require(name not in seen_ecus, f"preset {file_path}: duplicate ECU name {name!r}")
        seen_ecus.add(name)

        periodic: list[PeriodicMessage] = []
        for msg in entry.get("periodic", []):
            _require(isinstance(msg, dict), f"ECU {name!r}: periodic entries must be objects")
            can_id = msg.get("can_id")
            dlc = msg.get("dlc")
            period_ms = msg.get("period_ms")
            pattern = msg.get("pattern")
            _require(
                isinstance(can_id, int) and 0 <= can_id <= 0x1FFFFFFF,
                f"ECU {name!r}: invalid can_id {can_id}",
            )
            _require(isinstance(dlc, int) and 0 <= dlc <= 8, f"ECU {name!r}: invalid dlc {dlc}")
            _require(
                isinstance(period_ms, int) and period_ms >= 1,
                f"ECU {name!r}: invalid period_ms {period_ms}",
            )
            _require(
                pattern in PATTERNS,
                f"ECU {name!r}: unknown pattern {pattern!r} (expected one of {PATTERNS})",
            )
            periodic.append(
                PeriodicMessage(can_id=can_id, dlc=dlc, period_ms=period_ms, pattern=str(pattern))
            )
        ecus.append((name, bus, base, tuple(periodic)))

    return Preset(
        name=str(raw.get("name", file_path.stem)),
        buses=tuple(buses),
        ecus=tuple(ecus),
    )


class PresetService:
    """Loads the configured preset (bundled default, CANFORGE_PRESET overrides)."""

    def __init__(self, default_path: str) -> None:
        """Store the default preset path; the only supported name is 'demo_vehicle'."""
        self._default_path = default_path

    def load(self, name: str) -> Preset:
        """Load a preset by name (currently only 'demo_vehicle')."""
        if name != "demo_vehicle":
            raise PresetError(f"unknown preset: {name!r} (supported: 'demo_vehicle')")
        return load_preset(self._default_path)

    def load_default(self) -> Preset:
        """Load the configured default preset.

        Used by the topology endpoints to describe the configured buses/ECUs
        (status ``idle``/``offline``) before the first simulation session.
        """
        return load_preset(self._default_path)
