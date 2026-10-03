# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Module entry point: ``python -m canforge_analytics``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
