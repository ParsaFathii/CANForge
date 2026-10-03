# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""WebSocket subpackage: connection manager and /ws endpoint."""

from .manager import CHANNELS, ConnectionManager

__all__ = ["CHANNELS", "ConnectionManager"]
