# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Shared backend exceptions mapped to HTTP responses in the API layer."""


class SemanticError(Exception):
    """Semantic request error (unknown bus/ECU/DID, wrong state, ...).

    The API layer maps this to HTTP 400 with ``{"detail": str(exc)}``.
    """


class ConflictError(SemanticError):
    """State conflict (e.g. starting a simulation that is already running).

    The API layer maps this to HTTP 409 with ``{"detail": str(exc)}``.
    """
