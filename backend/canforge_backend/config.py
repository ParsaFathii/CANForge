# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Environment-driven settings for the CANForge backend.

Plain ``os.environ`` parsing on purpose: no extra runtime dependency is needed.
See ``.env.example`` at the repository root for the documented variables.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent
BACKEND_ROOT = PACKAGE_ROOT.parent

_BUNDLED_PRESET = PACKAGE_ROOT / "data" / "demo_vehicle.json"
_BUNDLED_DBC = PACKAGE_ROOT / "data" / "canforge_demo_dbc.json"

_DEFAULT_LIB_DIRS = [
    BACKEND_ROOT / "engine" / "build",
    BACKEND_ROOT.parent / "engine" / "build",
    BACKEND_ROOT,
]

VALID_ENGINE_MODES = ("auto", "native", "fallback")


def _env_str(key: str, default: str) -> str:
    value = os.environ.get(key)
    return default if value is None or value.strip() == "" else value.strip()


def _env_int(key: str, default: int, minimum: int | None = None, maximum: int | None = None) -> int:
    raw = os.environ.get(key)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw.strip(), 0)
    except ValueError as exc:  # invalid value -> hard error, fail fast
        raise ValueError(f"{key}={raw!r} is not a valid integer") from exc
    if minimum is not None and value < minimum:
        raise ValueError(f"{key}={value} is below the minimum {minimum}")
    if maximum is not None and value > maximum:
        raise ValueError(f"{key}={value} is above the maximum {maximum}")
    return value


@dataclass
class Settings:
    """Immutable runtime configuration resolved from environment variables."""

    host: str = "127.0.0.1"
    port: int = 8000
    engine_mode: str = "auto"  # auto | native | fallback (the *setting*, not the active mode)
    engine_lib_path: str | None = None
    preset_path: str = field(default_factory=lambda: str(_BUNDLED_PRESET))
    dbc_path: str = field(default_factory=lambda: str(_BUNDLED_DBC))
    frame_buffer: int = 10000
    ws_batch_ms: int = 100
    replay_sample_path: str = field(
        default_factory=lambda: str(BACKEND_ROOT.parent / "examples" / "logs" / "demo_session.json")
    )

    @classmethod
    def from_env(cls) -> Settings:
        """Build settings from the current process environment."""
        mode = _env_str("CANFORGE_ENGINE_MODE", "auto").lower()
        if mode not in VALID_ENGINE_MODES:
            raise ValueError(
                f"CANFORGE_ENGINE_MODE={mode!r} is invalid (expected auto|native|fallback)"
            )
        lib = os.environ.get("CANFORGE_ENGINE_LIB")
        lib = None if lib is None or lib.strip() == "" else lib.strip()
        return cls(
            host=_env_str("CANFORGE_HOST", "127.0.0.1"),
            port=_env_int("CANFORGE_PORT", 8000, minimum=1, maximum=65535),
            engine_mode=mode,
            engine_lib_path=lib,
            preset_path=_env_str("CANFORGE_PRESET", str(_BUNDLED_PRESET)),
            dbc_path=_env_str("CANFORGE_DBC", str(_BUNDLED_DBC)),
            frame_buffer=_env_int("CANFORGE_FRAME_BUFFER", 10000, minimum=100, maximum=1_000_000),
            ws_batch_ms=_env_int("CANFORGE_WS_BATCH_MS", 100, minimum=10, maximum=5000),
            replay_sample_path=_env_str(
                "CANFORGE_SAMPLE_LOG",
                str(BACKEND_ROOT.parent / "examples" / "logs" / "demo_session.json"),
            ),
        )

    def engine_lib_candidates(self) -> list[str]:
        """Candidate paths for the native engine shared library, in priority order."""
        candidates: list[str] = []
        if self.engine_lib_path:
            candidates.append(self.engine_lib_path)
        for directory in _DEFAULT_LIB_DIRS:
            candidates.append(str(directory / "libcanforge_engine.so"))
        return candidates
