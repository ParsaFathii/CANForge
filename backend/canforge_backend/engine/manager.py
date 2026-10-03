# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Engine manager: mode selection (auto / native / fallback) for the backend."""

from __future__ import annotations

import logging

from .base import EngineInterface
from .fallback import FallbackEngine
from .native import NativeEngine

LOGGER = logging.getLogger(__name__)


class EngineManager:
    """Creates the engine according to the configured mode.

    - ``native``  : require libcanforge_engine.so (fail fast when missing)
    - ``fallback``: always use the pure-Python engine
    - ``auto``    : try native first, fall back with a logged warning
    """

    def __init__(self, mode: str = "auto", lib_path: str | None = None) -> None:
        """Create the engine for the requested mode."""
        self._mode_setting = mode
        self._engine: EngineInterface
        self._active_mode: str
        if mode == "native":
            self._engine = NativeEngine(lib_path)
            self._active_mode = "native"
        elif mode == "fallback":
            self._engine = FallbackEngine()
            self._active_mode = "fallback"
        elif mode == "auto":
            try:
                self._engine = NativeEngine(lib_path)
                self._active_mode = "native"
                LOGGER.info("engine mode: native (%s)", NativeEngine.__name__)
            except FileNotFoundError as exc:
                self._engine = FallbackEngine()
                self._active_mode = "fallback"
                LOGGER.warning("native engine unavailable (%s); using the fallback engine", exc)
        else:
            raise ValueError(f"invalid engine mode: {mode!r} (expected auto|native|fallback)")

    @property
    def engine(self) -> EngineInterface:
        """The active engine instance."""
        return self._engine

    @property
    def mode_setting(self) -> str:
        """The configured mode (auto/native/fallback), as reported by /config."""
        return self._mode_setting

    @property
    def active_mode(self) -> str:
        """The mode actually in use (native/fallback), as reported by /health."""
        return self._active_mode

    def shutdown(self) -> None:
        """Stop the engine and release native resources when applicable."""
        try:
            self._engine.reset()
        except Exception:  # noqa: BLE001 - shutdown must never raise
            LOGGER.exception("engine shutdown failed")
        closer = getattr(self._engine, "close", None)
        if callable(closer):
            try:
                closer()
            except Exception:  # noqa: BLE001
                LOGGER.exception("engine close failed")
