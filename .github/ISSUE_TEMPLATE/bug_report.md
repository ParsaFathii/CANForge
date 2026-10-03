---
name: Bug report
about: Report something in CANForge that does not behave as documented or expected
title: "[bug] short summary"
labels: ["bug", "triage"]
assignees: []
---

<!-- CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory — Copyright © 2026 Parsa Fathi — SPDX-License-Identifier: Apache-2.0 -->

CANForge is an **educational** CAN bus simulator. Please make sure the behavior you
report is about the simulator (API, engine, UI, tooling) and not about a real vehicle.

## Summary

<!-- A clear and concise description of the problem. -->

## Component

<!-- Check the affected component(s). -->

- [ ] Protocol (C)
- [ ] Engine (C++)
- [ ] Backend (Python)
- [ ] Analytics (Python)
- [ ] Web (React)
- [ ] Flutter
- [ ] Android (Kotlin)
- [ ] Docs / CI

## Steps to reproduce

1. Start the backend with `...`
2. Open `...`
3. Send `...`

## Expected behavior

<!-- What you expected to happen, with a reference to the docs/README if possible. -->

## Actual behavior

<!-- What actually happened, including the exact values you observed. -->

## Environment

- **Component + version:** <!-- e.g. backend 1.0.0, web @ commit abc1234 -->
- **Operating system:** <!-- e.g. Debian 13, Windows 11, Android 14 -->
- **How you run CANForge:** <!-- e.g. uvicorn backend, npm run dev, Flutter debug, replay of examples/logs/demo_session.json -->
- **Engine mode:** <!-- native (libcanforge_engine.so) or fallback (pure Python), from /api/v1/health -->

## Logs / screenshots

<!--
Paste relevant logs, pytest/ctest output or browser console errors inside a code block.
Add screenshots for UI issues. Do NOT paste secrets or credentials — CANForge needs none.
-->
