#!/usr/bin/env python3
# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0
"""End-to-end pipeline check for CANForge.

Boots the FastAPI backend (which drives the C++ native engine through the
ctypes bridge when ``libcanforge_engine`` is available), then verifies the
full simulation pipeline over real HTTP + WebSocket connections:

    Virtual ECUs -> C++ engine (native) -> Python backend -> WS/REST -> client

Usage (from the repository root, backend installed editable)::

    python3 scripts/e2e_check.py [--port 8010]

Exit code 0 = all checks passed, 1 = failure (details printed).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
SAMPLE_LOG = REPO_ROOT / "examples" / "logs" / "demo_session.json"

CHECKS: list[tuple[str, str]] = []  # (name, status)


def record(name: str, ok: bool, detail: str = "") -> None:
    status = "PASS" if ok else "FAIL"
    CHECKS.append((name, status))
    suffix = f" — {detail}" if detail else ""
    print(f"[{status}] {name}{suffix}")


class Backend:
    """Uvicorn subprocess wrapper."""

    def __init__(self, port: int) -> None:
        self.port = port
        self.proc: subprocess.Popen[bytes] | None = None

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> None:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(BACKEND_DIR) + os.pathsep + env.get("PYTHONPATH", "")
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "canforge_backend.main:app",
             "--host", "127.0.0.1", "--port", str(self.port)],
            cwd=str(BACKEND_DIR),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def wait_ready(self, timeout: float = 30.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                with httpx.Client(base_url=self.base, timeout=2.0) as client:
                    resp = client.get("/api/v1/health")
                    if resp.status_code == 200:
                        return True
            except httpx.HTTPError:
                pass
            if self.proc is not None and self.proc.poll() is not None:
                return False
            time.sleep(0.4)
        return False

    def stop(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)


def valid_frame_shape(frame: dict[str, Any]) -> bool:
    required = ("can_id", "can_id_hex", "extended", "dlc", "data", "data_hex",
                "timestamp", "channel", "direction", "flags")
    if not all(key in frame for key in required):
        return False
    if not isinstance(frame["data"], list) or len(frame["data"]) != frame["dlc"]:
        return False
    return frame["direction"] in ("tx", "rx")


async def ws_checks(base_url: str) -> None:
    """WebSocket leg of the pipeline: frames/statistics channels + ping/pong."""
    import websockets

    uri = f"ws://127.0.0.1:{base_url.rsplit(':', 1)[1]}/ws"
    async with websockets.connect(uri, open_timeout=10) as ws:
        await ws.send(json.dumps({"type": "subscribe",
                                  "channels": ["frames", "statistics"]}))
        got_frames = got_stats = got_pong = False
        saw_injected_id = False
        deadline = time.monotonic() + 12.0
        while time.monotonic() < deadline and not (got_frames and got_stats and saw_injected_id):
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=max(0.5, deadline - time.monotonic()))
            except asyncio.TimeoutError:
                break
            msg = json.loads(raw)
            if msg.get("channel") == "frames":
                items = msg.get("data", [])
                if items and all(valid_frame_shape(f) for f in items):
                    got_frames = True
                if any(f.get("can_id") == 0x5AA for f in items):
                    saw_injected_id = True
            elif msg.get("channel") == "statistics":
                data = msg.get("data", {})
                if data.get("total_frames", 0) > 0 and "frames_per_second" in data:
                    got_stats = True
        record("ws: frames channel streams valid FRAME objects", got_frames)
        record("ws: statistics channel pushes live stats", got_stats)

        # Frame injection -> appears on the WS frames channel (pipeline proof).
        async with httpx.AsyncClient(base_url=base_url, timeout=5.0) as client:
            await client.post("/api/v1/frames", json={
                "bus": "sim_bus_1", "can_id": 0x5AA, "dlc": 3,
                "data": [0xDE, 0xAD, 0x0A], "extended": False, "direction": "tx",
            })
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline and not saw_injected_id:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=max(0.5, deadline - time.monotonic()))
            except asyncio.TimeoutError:
                break
            msg = json.loads(raw)
            if msg.get("channel") == "frames" and any(
                    f.get("can_id") == 0x5AA for f in msg.get("data", [])):
                saw_injected_id = True
        record("ws: injected frame 0x5AA travels backend -> WS client", saw_injected_id)

        # ping/pong + unsubscribe semantics
        await ws.send(json.dumps({"type": "ping"}))
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline and not got_pong:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=max(0.5, deadline - time.monotonic()))
            except asyncio.TimeoutError:
                break
            if json.loads(raw).get("type") == "pong":
                got_pong = True
        record("ws: ping -> pong", got_pong)

        await ws.send(json.dumps({"type": "unsubscribe", "channels": ["frames"]}))
        # Statistics is still subscribed, so messages keep flowing: watch for a
        # bounded window and fail only if FRAMES messages keep arriving in it.
        unsubscribe_deadline = time.monotonic() + 3.0
        frames_kept_coming = False
        while time.monotonic() < unsubscribe_deadline:
            try:
                raw = await asyncio.wait_for(
                    ws.recv(), timeout=max(0.2, unsubscribe_deadline - time.monotonic()))
            except asyncio.TimeoutError:
                break
            if json.loads(raw).get("channel") == "frames":
                frames_kept_coming = True
                break
        record("ws: unsubscribe stops frames channel (statistics keeps flowing)",
               not frames_kept_coming)


def main() -> int:
    parser = argparse.ArgumentParser(description="CANForge end-to-end pipeline check")
    parser.add_argument("--port", type=int, default=8010)
    args = parser.parse_args()

    backend = Backend(args.port)
    backend.start()
    try:
        if not backend.wait_ready():
            print("FATAL: backend did not become ready", file=sys.stderr)
            return 1
        with httpx.Client(base_url=backend.base, timeout=10.0) as client:
            # -- health / static endpoints --------------------------------------------------
            health = client.get("/api/v1/health").json()
            record("health endpoint reports ok", health.get("status") == "ok")
            mode = health.get("engine", {}).get("mode", "unknown")
            print(f"       engine mode: {mode}")
            record("native C++ engine active (ctypes bridge)", mode == "native",
                   "fallback Python engine in use — build engine/ to activate native mode"
                   if mode != "native" else "")

            buses = client.get("/api/v1/buses").json().get("buses", [])
            record("buses endpoint lists the demo bus as idle (pre-session)",
                   any(b.get("name") == "sim_bus_1" and b.get("bitrate") == 500000
                       and b.get("status") == "idle" and b.get("ecu_count") == 4
                       for b in buses))

            ecus = client.get("/api/v1/ecus").json().get("ecus", [])
            record("ecus endpoint lists the four virtual ECUs (offline pre-session)",
                   {e.get("name") for e in ecus} >=
                   {"EngineECU", "TransmissionECU", "BodyECU", "InstrumentClusterECU"}
                   and all(e.get("status") == "offline" for e in ecus))

            # -- simulation pipeline --------------------------------------------------------
            started = client.post("/api/v1/simulation/start", json={}).json()
            record("simulation start", started.get("started") is True)
            session_id = started.get("session_id", "")

            duplicate = client.post("/api/v1/simulation/start", json={})
            record("duplicate start rejected with 409", duplicate.status_code == 409)

            running_buses = client.get("/api/v1/buses").json().get("buses", [])
            record("buses endpoint reports the running demo bus",
                   any(b.get("name") == "sim_bus_1" and b.get("status") == "running"
                       and b.get("ecu_count") == 4 for b in running_buses))

            time.sleep(2.5)
            frames = client.get("/api/v1/frames", params={"limit": 50}).json()
            record("frames flow through the engine (GET /frames)",
                   frames.get("total", 0) > 0
                   and all(valid_frame_shape(f) for f in frames.get("frames", [])),
                   f"total={frames.get('total', 0)}")

            stats = client.get("/api/v1/statistics").json()
            record("statistics: fps > 0 with 4 active ECUs",
                   stats.get("frames_per_second", 0) > 0
                   and stats.get("active_ecu_count") == 4
                   and stats.get("total_frames", 0) > 0,
                   f"fps={stats.get('frames_per_second'):.1f}")

            hist = stats.get("history", [])
            record("statistics: history samples recorded", len(hist) >= 1
                   and all(h.get("fps", 0) >= 0 for h in hist))

            # -- frame injection + validation ----------------------------------------------
            accepted = client.post("/api/v1/frames", json={
                "bus": "sim_bus_1", "can_id": 0x123, "dlc": 4,
                "data": [1, 2, 3, 4], "extended": False, "direction": "rx",
            })
            record("valid frame injection accepted (202)",
                   accepted.status_code == 202 and accepted.json().get("accepted") is True)

            bad_payloads = [
                {"bus": "sim_bus_1", "can_id": 0x123, "dlc": 2, "data": [1, 256],
                 "extended": False, "direction": "tx"},          # byte out of range
                {"bus": "sim_bus_1", "can_id": 0x123, "dlc": 3, "data": [1, 2],
                 "extended": False, "direction": "tx"},          # dlc mismatch
                {"bus": "sim_bus_1", "can_id": 0x800, "dlc": 1, "data": [1],
                 "extended": False, "direction": "tx"},          # std id overflow
                {"bus": "sim_bus_1", "can_id": 0x123, "dlc": 9, "data": list(range(9)),
                 "extended": False, "direction": "tx"},          # dlc > 8
            ]
            all_422 = all(client.post("/api/v1/frames", json=p).status_code == 422
                          for p in bad_payloads)
            record("malformed frames rejected with 422 (4 cases)", all_422)

            filtered = client.get("/api/v1/frames",
                                  params={"can_id": 0x123, "direction": "rx"}).json()
            record("frame query filters (can_id + direction)",
                   all(f.get("can_id") == 0x123 and f.get("direction") == "rx"
                       for f in filtered.get("frames", [])))

            # -- signals ---------------------------------------------------------------------
            db = client.get("/api/v1/signals").json().get("database", {})
            messages = {m.get("name") for m in db.get("messages", [])}
            record("signal database exposes demo messages",
                   {"EngineStatus", "TransmissionStatus", "BodyStatus",
                    "InstrumentCluster"} <= messages)

            # EngineRPM: start_bit 0, 16 bit, intel, unsigned, scale 0.25
            decode = client.post("/api/v1/signals/decode", json={
                "can_id": 0x100, "data": [0x10, 0x27, 0, 0, 0, 0, 0, 0]}).json()
            sigs = {s["name"]: s for s in decode.get("signals", [])}
            record("signal decode: EngineRPM raw 10000 -> 2500.0 rpm",
                   abs(sigs.get("EngineRPM", {}).get("physical_value", -1) - 2500.0) < 1e-9)

            unknown = client.post("/api/v1/signals/decode",
                                  json={"can_id": 0x7FF, "data": [0]})
            record("decode of unknown CAN id rejected (400)", unknown.status_code == 400)

            # -- diagnostics (simulated!) ----------------------------------------------------
            ident = client.post("/api/v1/diagnostics/read",
                                json={"ecu": "EngineECU", "service": "identify"}).json()
            record("diagnostics identify returns synthetic identity",
                   ident.get("result", {}).get("synthetic_vin", "").startswith("CFSIM"))

            dtcs = client.post("/api/v1/diagnostics/read",
                               json={"ecu": "EngineECU", "service": "read_dtc"}).json()
            record("diagnostics read_dtc lists simulated CF codes",
                   all(str(d.get("code", "")).startswith("CF")
                       for d in dtcs.get("dtcs", [])) and len(dtcs.get("dtcs", [])) > 0)

            cleared = client.post("/api/v1/diagnostics/clear",
                                  json={"ecu": "EngineECU"}).json()
            after = client.post("/api/v1/diagnostics/read",
                                json={"ecu": "EngineECU", "service": "read_dtc"}).json()
            record("diagnostics clear empties simulated DTC store",
                   cleared.get("cleared", 0) >= 1 and after.get("dtcs", []) == [])

            # -- WebSocket leg ---------------------------------------------------------------
            asyncio.run(ws_checks(backend.base))

            # -- stop / restart ----------------------------------------------------------------
            stopped = client.post("/api/v1/simulation/stop", json={}).json()
            record("simulation stop returns session summary",
                   stopped.get("stopped") is True
                   and stopped.get("summary", {}).get("total_frames", 0) > 0)

            restart = client.post("/api/v1/simulation/start", json={})
            record("fresh session after stop (restart works)",
                   restart.status_code == 200 and restart.json().get("started") is True)
            if restart.status_code == 200:
                client.post("/api/v1/simulation/stop", json={})

            # -- replay (needs a live bus: replay injects frames on the running bus) ------
            no_sim = client.post("/api/v1/simulation/replay",
                                 json={"source": "sample", "speed": 1.0})
            record("replay without a running simulation rejected (400)",
                   no_sim.status_code == 400)

            if SAMPLE_LOG.is_file():
                client.post("/api/v1/simulation/start", json={})
                replay = client.post("/api/v1/simulation/replay",
                                     json={"source": "sample", "speed": 5.0}).json()
                ok = replay.get("started") is True and replay.get("frame_count", 0) > 0
                record("replay: sample session starts at 5x speed", ok,
                       f"{replay.get('frame_count', 0)} frames")
                time.sleep(0.6)
                paused = client.post("/api/v1/simulation/replay/control",
                                     json={"action": "pause"}).json()
                record("replay: pause", paused.get("state") == "paused")
                resumed = client.post("/api/v1/simulation/replay/control",
                                      json={"action": "resume"}).json()
                record("replay: resume", resumed.get("state") == "running")
                interrupted = client.post("/api/v1/simulation/replay/control",
                                          json={"action": "stop"}).json()
                record("replay: interruption (stop) honored",
                       interrupted.get("state") == "stopped")
                client.post("/api/v1/simulation/stop", json={})
            else:
                record("replay: sample session (skipped — examples/logs/demo_session.json "
                       "not generated yet)", True)

            # -- log export --------------------------------------------------------------------
            export_json = client.get("/api/v1/logs/export",
                                     params={"format": "json", "session": "current"})
            payload = export_json.json()
            try:
                parsed = json.loads(payload.get("content", "{}"))
            except (json.JSONDecodeError, TypeError):
                parsed = {}
            ok_json = (export_json.status_code == 200
                       and payload.get("format") == "json"
                       and "frames" in parsed and len(parsed["frames"]) > 0)
            export_csv = client.get("/api/v1/logs/export",
                                    params={"format": "csv", "session": "current"})
            ok_csv = (export_csv.status_code == 200
                      and export_csv.json().get("content", "").startswith("timestamp,"))
            record("log export JSON + CSV", ok_json and ok_csv)
    finally:
        backend.stop()

    failures = [name for name, status in CHECKS if status == "FAIL"]
    print("-" * 72)
    print(f"E2E RESULT: {len(CHECKS) - len(failures)}/{len(CHECKS)} checks passed")
    if failures:
        print("Failed checks:")
        for name in failures:
            print(f"  - {name}")
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
