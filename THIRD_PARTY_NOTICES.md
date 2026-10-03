<!-- CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory — Copyright © 2026 Parsa Fathi — SPDX-License-Identifier: Apache-2.0 -->

# Third-Party Notices

This file enumerates the third-party libraries CANForge depends on, their licenses,
their upstream sources and what they are used for. It complements the repository
[NOTICE](NOTICE) file; the project itself is licensed under the
[Apache License 2.0](LICENSE), Copyright © 2026 Parsa Fathi.

CANForge is original software created by Parsa Fathi and released under the Apache
License 2.0. **No third-party source code is vendored or copied into this
repository** — dependencies are declared in the standard manifests
(`backend/pyproject.toml`, `analytics/pyproject.toml`, `web/package.json`,
`mobile/flutter/pubspec.yaml`, `mobile/android/*.gradle.kts`) and fetched from
their package registries at build time.

## Backend (`backend/pyproject.toml`)

Runtime dependencies:

| Package | License | Upstream | Used for |
|---|---|---|---|
| FastAPI (≥ 0.110) | MIT | <https://github.com/fastapi/fastapi> | REST framework for the `/api/v1/*` routes and the interactive `/docs` / `/redoc` |
| Uvicorn `[standard]` (≥ 0.29) | BSD-3-Clause | <https://github.com/encode/uvicorn> | ASGI server that runs the FastAPI application |
| Pydantic (≥ 2.6) | MIT | <https://github.com/pydantic/pydantic> | Request/response schemas and validation for every API model |

The `uvicorn[standard]` extra installs performance-oriented components, each under
its own license — typically uvloop (MIT), httptools (BSD-3-Clause), websockets
(BSD-3-Clause), watchfiles (MIT) and python-dotenv (BSD-3-Clause). Transitive
dependencies (e.g. Starlette and AnyIO under FastAPI) likewise retain their own
licenses.

Development dependencies (extras `[dev]`):

| Package | License | Upstream | Used for |
|---|---|---|---|
| pytest (≥ 8.0) | MIT | <https://github.com/pytest-dev/pytest> | Backend test suite |
| httpx (≥ 0.27) | BSD-3-Clause | <https://github.com/encode/httpx> | HTTP client behind FastAPI's `TestClient` in the tests |
| ruff (≥ 0.4) | MIT | <https://github.com/astral-sh/ruff> | Linting and style checks |

Build system: setuptools (MIT, <https://github.com/pypa/setuptools>) via the
standard `setuptools.build_meta` backend.

## Analytics (`analytics/pyproject.toml`)

The analytics package is intentionally **stdlib-only at runtime** — there are no
third-party runtime dependencies. Development tooling (extras `[dev]`):
**pytest** (MIT) and **ruff** (MIT) as above.

## Web dashboard (`web/package.json`)

Runtime dependencies:

| Package | License | Upstream | Used for |
|---|---|---|---|
| react (^ 19.2.8) | MIT | <https://github.com/facebook/react> | UI framework |
| react-dom (^ 19.2.8) | MIT | <https://github.com/facebook/react> | DOM renderer for React |
| react-router-dom (^ 6.30.6) | MIT | <https://github.com/remix-run/react-router> | Client-side routing between the dashboard pages |
| recharts (^ 3.10.1) | MIT | <https://github.com/recharts/recharts> | Statistics charts (frames/s history, utilization) |
| zustand (^ 5.0.15) | MIT | <https://github.com/pmndrs/zustand> | Lightweight state stores (settings, frames, connection) |
| lucide-react (^ 1.50.0) | ISC | <https://github.com/lucide-icons/lucide> | Icon set used across the UI |

Development dependencies:

| Package | License | Upstream | Used for |
|---|---|---|---|
| vite (^ 8.3.0) | MIT | <https://github.com/vitejs/vite> | Dev server (with `/api` + `/ws` proxy) and production bundler |
| @vitejs/plugin-react (^ 6.1.1) | MIT | <https://github.com/vitejs/vite-plugin-react> | React fast-refresh integration for Vite |
| typescript (~ 6.0.2) | Apache-2.0 | <https://github.com/microsoft/TypeScript> | Type checking and `tsc -b` build step |
| vitest (^ 5.0.3) | MIT | <https://github.com/vitest-dev/vitest> | Unit/component test runner |
| jsdom (^ 30.1.1) | MIT | <https://github.com/jsdom/jsdom> | DOM environment for the tests |
| @testing-library/react (^ 16.3.3) | MIT | <https://github.com/testing-library> | Component testing utilities |
| @testing-library/jest-dom (^ 7.0.1) | MIT | <https://github.com/testing-library> | DOM assertion matchers |
| @testing-library/user-event (^ 14.6.7) | MIT | <https://github.com/testing-library> | User-interaction simulation in tests |
| tailwindcss (^ 4.3.3) + @tailwindcss/vite (^ 4.3.3) | MIT | <https://github.com/tailwindlabs/tailwindcss> | Utility-first CSS and its Vite plugin |
| oxlint (^ 1.81.0) | MIT | <https://github.com/oxc-project/oxc> | Fast JavaScript/TypeScript linter (`npm run lint`) |
| @types/node, @types/react, @types/react-dom | MIT | <https://github.com/DefinitelyTyped/DefinitelyTyped> | Type definitions for Node, React and ReactDOM |

## Flutter client (`mobile/flutter/pubspec.yaml`)

| Package | License | Upstream | Used for |
|---|---|---|---|
| Flutter SDK | BSD-3-Clause | <https://github.com/flutter/flutter> | Application framework (Android + desktop) |
| http (^ 1.2.0) | BSD-3-Clause | <https://pub.dev/packages/http> | REST calls to the CANForge backend |
| intl (^ 0.19.0) | BSD-3-Clause | <https://pub.dev/packages/intl> | Number/date formatting |
| provider (^ 6.1.0) | MIT | <https://pub.dev/packages/provider> | `ChangeNotifierProvider` app-state wiring |
| web_socket_channel (^ 3.0.0) | BSD-3-Clause | <https://pub.dev/packages/web_socket_channel> | WebSocket client for the `/ws` live feed |
| flutter_lints (^ 5.0.0) (dev) | BSD-3-Clause | <https://pub.dev/packages/flutter_lints> | Recommended static-analysis rule set |
| flutter_test (SDK, dev) | BSD-3-Clause | <https://github.com/flutter/flutter> | Unit and widget test framework |

## Android client (`mobile/android/`)

Declared in `mobile/android/build.gradle.kts`, `settings.gradle.kts` and
`mobile/android/app/build.gradle.kts`:

| Dependency | License | Upstream | Used for |
|---|---|---|---|
| Kotlin (2.0.20 — stdlib + Android/Compose/serialization plugins) | Apache-2.0 | <https://github.com/JetBrains/kotlin> | Implementation language and compiler plugins |
| Jetpack Compose (BOM 2024.09.03: ui, material3, material-icons-extended, tooling) | Apache-2.0 | <https://developer.android.com/jetpack/compose> | Declarative Android UI |
| androidx.activity:activity-compose (1.9.2) | Apache-2.0 | <https://developer.android.com/jetpack/androidx> | Compose activity integration |
| androidx.navigation:navigation-compose (2.8.1) | Apache-2.0 | <https://developer.android.com/jetpack/androidx> | In-app navigation |
| androidx.lifecycle (viewmodel-compose / viewmodel-ktx, 2.8.6) | Apache-2.0 | <https://developer.android.com/jetpack/androidx> | MVVM view models |
| Retrofit (2.11.0, incl. kotlinx-serialization converter) | Apache-2.0 | <https://github.com/square/retrofit> | Typed REST client for the `/api/v1/*` endpoints |
| OkHttp (4.12.0) | Apache-2.0 | <https://github.com/square/okhttp> | HTTP + WebSocket transport |
| kotlinx-serialization-json (1.7.3) | Apache-2.0 | <https://github.com/Kotlin/kotlinx.serialization> | JSON (de)serialization of the API contract |
| kotlinx-coroutines (1.8.1, android + test) | Apache-2.0 | <https://github.com/Kotlin/kotlinx.coroutines> | Asynchronous flows (`StateFlow`, coroutines) |
| JUnit (4.13.2, test) | EPL-1.0 | <https://github.com/junit-team/junit4> | Pure-JVM unit tests |
| MockWebServer (4.12.0, test) | Apache-2.0 | <https://github.com/square/okhttp> | Scripted HTTP responses in tests |
| Android Gradle Plugin (8.6.1) | Apache-2.0 | <https://developer.android.com/build/releases/gradle-plugin> | Android build tooling |
| Gradle (8.9, wrapper) | Apache-2.0 | <https://gradle.org> | Build system (wrapper script committed) |

The Android SDK itself is **not** distributed with this repository; downloading it
from Google is subject to the Android Software Development Kit License Agreement.

## C / C++ (`protocol/`, `engine/`)

The C11 protocol library and the C++20 engine have **no external library
dependencies** — they use only the respective language standard libraries. The
build system is **CMake** (BSD-3-Clause, <https://cmake.org>), invoked with
standard compilers (e.g. GCC or Clang), which are independent tools not distributed
with this project.

## Runtimes and Toolchains

Python (<https://www.python.org> — PSF License), Node.js (<https://nodejs.org> —
MIT), the JDK (<https://openjdk.org> — GPLv2 with Classpath exception), the Flutter
SDK (BSD-3-Clause) and the Android SDK (Google terms) are prerequisites used to
build and run CANForge; they are not bundled, and their licenses remain with their
owners.

## Original Content and Trademarks

- All diagrams, sample data (presets, signal database, diagnostics demo data,
  pattern vectors), screenshots, icons and branding in this repository are
  **original works of the CANForge project** (Copyright © 2026 Parsa Fathi).
- Third-party names, product names and trademarks (e.g. Android, Kotlin, Flutter,
  React) belong to their respective owners and are referenced in this project for
  description and compatibility identification only, without endorsement.

---

Copyright © 2026 Parsa Fathi — Apache-2.0. See [LICENSE](LICENSE) and
[NOTICE](NOTICE).
