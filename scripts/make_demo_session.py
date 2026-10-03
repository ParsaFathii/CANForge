#!/usr/bin/env python3
# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0
"""Regenerate the bundled sample session ``examples/logs/demo_session.*``.

Runs a real backend simulation session (native C++ engine when available)
against the ``demo_vehicle`` preset and exports the recorded frames in all
three supported log formats (JSON / CSV / TXT).

Usage (from the repository root)::

    python3 scripts/make_demo_session.py [--duration 4.0] [--port 8012]
"""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
OUT_DIR = REPO_ROOT / "examples" / "logs"


def main() -> int:
    parser = argparse.ArgumentParser(description="Regenerate the demo session logs")
    parser.add_argument("--duration", type=float, default=4.0,
                        help="simulation duration in seconds (default 4.0)")
    parser.add_argument("--port", type=int, default=8012)
    args = parser.parse_args()

    env = dict(os.environ)
    env["PYTHONPATH"] = str(BACKEND_DIR) + os.pathsep + env.get("PYTHONPATH", "")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "canforge_backend.main:app",
         "--host", "127.0.0.1", "--port", str(args.port)],
        cwd=str(BACKEND_DIR), env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    base = f"http://127.0.0.1:{args.port}"
    try:
        ready = False
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline:
            try:
                if httpx.get(f"{base}/api/v1/health", timeout=2.0).status_code == 200:
                    ready = True
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.4)
        if not ready:
            print("FATAL: backend did not start", file=sys.stderr)
            return 1

        with httpx.Client(base_url=base, timeout=15.0) as client:
            mode = client.get("/api/v1/health").json()["engine"]["mode"]
            start = client.post("/api/v1/simulation/start", json={}).json()
            session_id = start["session_id"]
            time.sleep(args.duration)
            stop = client.post("/api/v1/simulation/stop", json={}).json()
            total = stop["summary"]["total_frames"]

            OUT_DIR.mkdir(parents=True, exist_ok=True)
            for fmt, suffix in (("json", "json"), ("csv", "csv"), ("txt", "txt")):
                export = client.get("/api/v1/logs/export",
                                    params={"format": fmt, "session": session_id}).json()
                out_path = OUT_DIR / f"demo_session.{suffix}"
                out_path.write_text(export["content"], encoding="utf-8")
                print(f"wrote {out_path.relative_to(REPO_ROOT)} "
                      f"({out_path.stat().st_size} bytes)")

        print(f"session {session_id}: engine={mode} duration={args.duration}s "
              f"frames={total}")
        if total < 100:
            print("ERROR: suspiciously few frames recorded", file=sys.stderr)
            return 1
        return 0
    finally:
        if proc.poll() is None:
            proc.send_signal(signal.SIGTERM)
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
