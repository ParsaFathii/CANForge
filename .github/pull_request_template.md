<!-- CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory — Copyright © 2026 Parsa Fathi — SPDX-License-Identifier: Apache-2.0 -->

## Description

<!-- What does this PR change and why? Keep it short and factual. -->

## Related issue

<!-- "Fixes #123" / "Closes #123", or "n/a" if there is no issue. -->

## Type of change

<!-- Check the one that applies. -->

- [ ] Bug fix (`fix:`)
- [ ] New feature (`feat:`)
- [ ] Documentation (`docs:`)
- [ ] Refactoring (`refactor:`)
- [ ] Tests (`test:`)
- [ ] CI / tooling (`ci:` / `chore:`)

## Checklist

<!-- All boxes must be checked before requesting a review. -->

- [ ] The PR description explains **what** changes and **why**.
- [ ] A related issue is linked (or none exists).
- [ ] Tests were added or updated for the changed behavior.
- [ ] All five test suites pass locally with the exact commands:
  - Protocol (C): `cmake -S protocol -B protocol/build && cmake --build protocol/build --config Release && ctest --test-dir protocol/build -C Release --output-on-failure`
  - Engine (C++): `cmake -S engine -B engine/build && cmake --build engine/build -j && ctest --test-dir engine/build --output-on-failure`
  - Backend + Analytics (Python): `python -m pytest backend/tests -q && python -m pytest analytics/tests -q`
  - Web (React): `npx vitest run` (in `web/`)
  - Flutter: `flutter test` (in `mobile/flutter/`) and Android (Kotlin): `./gradlew --no-daemon :app:testDebugUnitTest` (in `mobile/android/`)
- [ ] Documentation was updated for user-facing changes — **English and Persian** (`docs/fa/`).
- [ ] Every new source file starts with the Apache-2.0 header comment
      (`CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory`,
      `Copyright © 2026 Parsa Fathi`, `SPDX-License-Identifier: Apache-2.0`).
- [ ] No secrets, tokens or credentials are introduced (CANForge needs none).
- [ ] The PR title follows the Conventional Commits style (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `ci:`, `chore:`).

## Additional notes

<!-- Screenshots, benchmark numbers, breaking changes, follow-up work, etc. -->
