# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""API subpackage: REST routes mounted under /api/v1."""

from .routes import router

__all__ = ["router"]
