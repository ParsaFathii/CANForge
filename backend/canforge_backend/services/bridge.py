# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Frame bridge: thread-safe handoff from engine callback threads into the
asyncio event loop.

The engine (native C++ thread or fallback Python thread) invokes the callback
with (frame, bus_name). The bridge appends to a ``collections.deque`` and
schedules a pump on the asyncio loop via ``loop.call_soon_threadsafe``. A
scheduled flag plus a re-check after draining guarantees that no frame is ever
stranded (classic producer/consumer wakeup without busy-waiting).
"""

from __future__ import annotations

import asyncio
import logging
import threading
from collections import deque
from collections.abc import Callable

from ..engine.base import Frame

LOGGER = logging.getLogger(__name__)

Consumer = Callable[[Frame, str], None]


class FrameBridge:
    """Bridges engine-thread callbacks onto the asyncio loop."""

    def __init__(self, loop: asyncio.AbstractEventLoop, consumers: list[Consumer]) -> None:
        """Create the bridge for one event loop and a list of consumers."""
        self._loop = loop
        self._consumers = consumers
        self._pending: deque[tuple[Frame, str]] = deque()
        self._scheduled = False
        self._lock = threading.Lock()
        self._closed = False

    def set_consumers(self, consumers: list[Consumer]) -> None:
        """Replace the consumer list (used during app assembly)."""
        self._consumers = consumers

    def submit(self, frame: Frame, bus: str) -> None:
        """Called from the engine thread: queue a frame and wake the loop."""
        with self._lock:
            if self._closed:
                return
            self._pending.append((frame, bus))
            already_scheduled = self._scheduled
            if not already_scheduled:
                self._scheduled = True
        if already_scheduled:
            return
        try:
            self._loop.call_soon_threadsafe(self._pump)
        except RuntimeError:
            # Loop is closing: flag back off so nothing is stranded later.
            with self._lock:
                self._scheduled = False

    def close(self) -> None:
        """Stop accepting frames (drain what is already queued)."""
        with self._lock:
            self._closed = True

    def _pump(self) -> None:
        """Run on the loop: drain the pending queue into the consumers."""
        while True:
            try:
                frame, bus = self._pending.popleft()
            except IndexError:
                break
            for consumer in self._consumers:
                try:
                    consumer(frame, bus)
                except Exception:  # noqa: BLE001 - one bad consumer must not stop the pump
                    LOGGER.exception("frame consumer raised")
        # Re-check after clearing the flag to close the check-then-append race:
        # any submit() that saw _scheduled=True is covered by this re-check.
        self._scheduled = False
        with self._lock:
            if self._pending:
                self._scheduled = True
                schedule = True
            else:
                schedule = False
        if schedule:
            try:
                self._loop.call_soon_threadsafe(self._pump)
            except RuntimeError:  # pragma: no cover - loop shutting down
                with self._lock:
                    self._scheduled = False
