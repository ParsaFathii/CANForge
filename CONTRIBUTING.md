<!-- CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory — Copyright © 2026 Parsa Fathi — SPDX-License-Identifier: Apache-2.0 -->

# Contributing to CANForge

Thank you for your interest in improving CANForge! This document describes how to
set up each component, the standards we hold contributions to, and how changes move
from idea to merged commit.

Before anything else, please read:

- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) — our community standards.
- [SECURITY.md](SECURITY.md) — how to report security issues (never via public issues).
- The top of this repository's shared worklog/contracts — the REST API, WebSocket
  and C ABI contracts are **frozen interfaces**: all clients depend on them, so
  changes require a proposal first.

> **Scope reminder:** CANForge is an educational simulator. Contributions must not
> introduce real-vehicle interfacing, random data in production paths, or
> undisclosed third-party content.

## Development Setup

All commands assume the repository root as the working directory. Each component
is self-contained and can be developed independently.

### C protocol layer (`protocol/`)

```bash
cmake -S protocol -B protocol/build
cmake --build protocol/build
ctest --test-dir protocol/build --output-on-failure
```

Requires a C11 compiler and CMake ≥ 3.16 (GCC 14 and Clang are tested).

### C++ engine (`engine/`)

```bash
cmake -S engine -B engine/build
cmake --build engine/build -j
ctest --test-dir engine/build --output-on-failure
./engine/build/pattern_dump    # cross-language pattern vectors (see below)
```

The engine links the protocol library automatically. `pattern_dump`'s output must
stay byte-identical to `examples/fixtures/pattern_vectors.json` — if you change a
pattern formula, regenerate the file and update the Python fallback and its tests
in the same change.

### Backend (`backend/`)

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/uvicorn canforge_backend.main:app --reload --port 8000   # run it
```

Configuration is environment-driven — copy [.env.example](.env.example) for the
documented variables. `native` engine mode requires
`engine/build/libcanforge_engine.so` to exist (otherwise use `auto`/`fallback`).

### Analytics (`analytics/`)

```bash
cd analytics
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/ruff check .
```

The runtime is Python-stdlib-only by design — do not add runtime dependencies.

### Web dashboard (`web/`)

```bash
cd web
npm install
npm run dev          # http://localhost:5173 (proxies /api and /ws to :8000)
```

Run the backend on port 8000 for live mode; without it the dashboard runs in
clearly-labeled demo mode.

### Flutter client (`mobile/flutter/`)

```bash
cd mobile/flutter
flutter pub get
flutter run
```

Point the app at the backend in Settings (default `http://10.0.2.2:8000` on the
Android emulator).

### Kotlin client (`mobile/android/`)

```bash
cd mobile/android
./gradlew assembleDebug
```

Requires JDK 17+ and the Android SDK (platform 35); the Gradle 8.9 wrapper is
committed so no Gradle installation is needed.

## Project Structure

| Directory | Contents |
|---|---|
| `protocol/` | C11 protocol library: frame model, CFW codec, filters, ring buffer + tests |
| `engine/` | C++20 engine, C ABI (`engine_c.h`), recorder/replay, `pattern_dump` + tests |
| `backend/` | FastAPI service: `api/` (REST), `ws/` (WebSocket), `services/`, `engine/` (native + fallback), `schemas/`, `data/` + pytest suite |
| `analytics/` | stdlib-only analysis package + CLI + tests |
| `web/` | React dashboard: `src/pages`, `components`, `api`, `ws`, `store`, `demo` |
| `mobile/flutter/` | Flutter client: `lib/models`, `services`, `state`, `screens`, `widgets` + tests |
| `mobile/android/` | Kotlin client: Compose UI, MVVM view models, Retrofit/OkHttp + JVM unit tests |
| `examples/` | `dbc/` (signal database), `ecus/` (presets), `logs/`, `fixtures/` (pattern vectors), `scripts/` |
| `docs/` | `assets/` (diagrams, screenshots) and `fa/` (Persian documentation) |
| `scripts/` | Developer helper scripts |
| `.github/` | CI workflows, issue templates, PR template |

## Coding Standards

### C (`protocol/`, engine C ABI)

- C11 only; no compiler-specific extensions in public headers.
- Build with `-Wall -Wextra -Wpedantic` (already enabled in both CMake projects);
  new code must compile **without warnings**.
- Public headers document every function; errors are returned as negative
  `cf_status_t` codes, never as output-only booleans.

### C++ (`engine/`)

- C++20; `-Wall -Wextra -Wpedantic` clean.
- Sanitizers (ASan + UBSan) run in CI — reproduce locally with the
  `-DCMAKE_CXX_FLAGS="-fsanitize=address,undefined -g"` build shown in
  [engine/README.md](engine/README.md).
- Determinism is a contract: no random data, no time sources in payload paths;
  pattern math must match the shared formulas exactly (including round-half-away-
  from-zero semantics).

### Python (`backend/`, `analytics/`)

- Type hints everywhere; Python 3.12 syntax is welcome.
- `ruff` clean (`line-length = 100`); docstrings for public functions.
- Pydantic models own the wire format — never hand-build contract JSON.

### Web (`web/`)

- TypeScript in strict mode; no `any` in new code.
- `oxlint` clean (`npm run lint`); components stay small and typed; state lives in
  Zustand stores, not in ad-hoc hooks.

### Flutter (`mobile/flutter/`)

- `dart format` applied before every commit; `flutter analyze` clean.
- Follow `analysis_options.yaml` (flutter_lints); models stay in `lib/models`,
  services own I/O, widgets stay presentational.

### Kotlin (`mobile/android/`)

- Idiomatic Kotlin; MVVM with `StateFlow<UiState>` — screens stay stateless.
- Wire JSON is mapped through `@SerialName` DTOs; never parse raw maps in UI code.
- Every change ships with unit tests (pure JVM, no device required).

## Testing Requirements

A change is not done until the relevant suites pass. Exact commands:

| Suite | Command |
|---|---|
| C protocol | `cmake -S protocol -B protocol/build && cmake --build protocol/build && ctest --test-dir protocol/build --output-on-failure` |
| C++ engine | `cmake -S engine -B engine/build && cmake --build engine/build && ctest --test-dir engine/build --output-on-failure` |
| Pattern vectors | `./engine/build/pattern_dump` — output must equal `examples/fixtures/pattern_vectors.json` |
| Backend | `cd backend && .venv/bin/pytest` |
| Analytics | `cd analytics && .venv/bin/pytest && .venv/bin/ruff check .` |
| Web | `cd web && npm run lint && npx vitest run && npm run build` |
| Flutter | `cd mobile/flutter && flutter analyze && flutter test` |
| Android | `cd mobile/android && ./gradlew :app:testDebugUnitTest assembleDebug` |

Rules of thumb:

- New behavior ⇒ new tests in the same pull request.
- Bug fix ⇒ a test that fails before the fix and passes after.
- Never weaken a test to make it pass; if the contract is wrong, propose changing
  the contract first.
- Report what you actually ran: exact commands, pass/fail counts, and any skips —
  do not claim unexecuted tests.

## Commit Conventions

We use [Conventional Commits](https://www.conventionalcommits.org/). Keep the
subject line under ~72 characters, imperative mood, lowercase after the prefix:

```
feat: add replay speed slider to the web dashboard
fix: clamp decode offsets for motorola signals
docs: expand the diagnostics section of the README
test: cover unknown-DID rejection in the backend
refactor: extract frame validation into a schema
chore: bump CMake minimum to 3.16
```

Real examples from this repository's history:

- `chore: initialize CANForge repository`
- `feat: implement portable CAN frame protocol`

One logical change per commit — formatting, refactors and behavior changes belong
in separate commits.

## Pull Request Process

1. Open an issue first for anything non-trivial and get a thumbs-up on the
   approach (especially for anything touching a frozen contract or a public
   schema).
2. Create a feature branch and make your changes with tests.
3. Fill in the pull request template — it asks you to confirm:
   - [ ] the change and its motivation are described clearly,
   - [ ] all relevant test suites were run and pass (list exact commands),
   - [ ] new/changed behavior is covered by tests,
   - [ ] code follows the component's standards above,
   - [ ] no secrets, random production data, or third-party content were added,
   - [ ] documentation (English, and `docs/fa/` where applicable) is updated,
   - [ ] every new file carries the Apache-2.0 header (see below).
4. Keep the PR small and focused; respond to review feedback with additional
   commits (do not force-push over reviewed history unless asked).
5. The maintainer merges once CI is green and the checklist is complete.

## Documentation Expectations

- The working language of the repository is **English** — code comments,
  identifiers, commit messages and docs.
- The Persian documentation in [`docs/fa/`](docs/fa/) is a first-class mirror: when
  you change user-facing behavior or documents, update (or coordinate the update
  of) the Persian counterpart in the same PR so the two languages stay in parity.
- Component-level docs live in each component's `README.md` (`protocol/`,
  `engine/`, `mobile/android/`, …); cross-cutting documentation lives in `docs/`.
- Screenshots and diagrams under `docs/assets/` must be regenerated after UI
  changes that alter what they depict.

## Copyright and License

- Every original source file starts with the standard header (adapted to the
  language's comment syntax):

  ```
  CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
  Copyright © 2026 Parsa Fathi
  SPDX-License-Identifier: Apache-2.0
  ```

- All contributions are accepted under **Apache-2.0**; by submitting a pull
  request you agree your contribution is licensed under
  [LICENSE](LICENSE) with attribution maintained as **Copyright © 2026 Parsa
  Fathi** for the combined work.
- Do not commit third-party source code, databases or datasets — dependencies are
  declared in the manifests (`pyproject.toml`, `package.json`, `pubspec.yaml`,
  Gradle files) and recorded in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- Never commit secrets, tokens or credentials — configuration goes through the
  [.env.example](.env.example) pattern.

---

Copyright © 2026 Parsa Fathi — Apache-2.0. CANForge is original software created
by Parsa Fathi and released under the Apache License 2.0.
