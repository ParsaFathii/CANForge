<!-- CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory — Copyright © 2026 Parsa Fathi — SPDX-License-Identifier: Apache-2.0 -->

# Security Policy

CANForge takes the security of its code and the safety of its users seriously.
This page explains what is supported, how to report problems, and — most
importantly — the safety boundary that applies to every use of this software.

## Supported Versions

| Version | Supported |
|---|---|
| 1.0.x | ✅ Yes — the actively maintained line on `main` |

Pre-release or feature branches are not supported. Please verify the issue against
the latest commit on `main` before reporting.

## Reporting a Vulnerability

**Please do not open public issues, discussions or pull requests for security
problems.**

Instead, use GitHub's **private security advisory** feature on this repository:

1. Go to <https://github.com/ParsaFathii/CANForge>.
2. Open the **Security** tab.
3. Select **Report a vulnerability** and describe the issue there.

Private security advisories go straight to the maintainer and keep the details
non-public until a fix is available. Please include:

- a description of the issue and its impact,
- steps or a minimal reproduction (the component and command involved),
- affected versions/commits,
- any suggested mitigation.

You should receive an acknowledgement within a few days. Please give us a
reasonable window to fix and coordinate disclosure before publishing anything.

## Secret Handling

- CANForge **needs no credentials to run**. The backend is configured entirely
  through `CANFORGE_*` environment variables documented in
  [.env.example](.env.example) — none of which are secrets.
- Never commit API tokens, passwords, keys or personal data to this repository,
  including inside logs, screenshots and test fixtures. If a secret has been
  committed accidentally, contact the maintainer via a private security advisory
  — do not simply open a PR that deletes the line.
- If you extend CANForge with something that needs credentials, keep them in your
  environment (for example a local `.env` file that is never committed) and follow
  the `.env.example` pattern when documenting.
- CI runs with short-lived, repository-scoped tokens only; contributors never need
  to supply secrets to run the test suites.

## Scope

In scope: anything shipped in this repository — the C/C++ protocol and engine
code, the Python backend and analytics package, the web/Flutter/Android clients,
build scripts, CI configuration and documentation.

Out of scope: attacks requiring physical access to a reviewer's machine, social
engineering, volumetric denial of service against the project's GitHub presence,
and reports from automated scanners that do not include a demonstrable impact.

## Safety Boundary — Read This First

CANForge is an **educational simulator**. Its safety model is a deliberate design
decision, not a missing feature:

- **No real-vehicle interfacing.** CANForge does not talk to physical CAN
  hardware, vehicle networks, or onboard diagnostics of any real vehicle. All
  buses and ECUs are virtual, in-process simulation objects.
- **It must not be used to bypass safety controls or manipulate real vehicles.**
  Connecting this software to a vehicle's systems, or using it to develop tooling
  intended for unauthorized vehicle access, is a misuse of the project and outside
  everything we can and will support.
- **Diagnostics are simulations.** The identify / read-data / read-DTC services
  operate on virtual ECUs with entirely synthetic data — DTC codes start with
  `CF` and synthetic VINs start with `CFSIM`, so they cannot be confused with real
  vehicle data.
- **Local-first deployment.** The backend binds to `127.0.0.1` by default, offers
  no authentication, and permits CORS only for `localhost`/`127.0.0.1` origins. It
  is designed for a single user on their own machine; do not expose it to untrusted
  networks.
- **No fleet/production claims.** Nothing in CANForge is validated for, or
  intended for, use in production vehicle engineering.

If you believe you have found a way this safety boundary could be weakened — for
example, code paths that could reach physical hardware — please report it through
the private security advisory channel above.

---

Copyright © 2026 Parsa Fathi — Apache-2.0. See [LICENSE](LICENSE).
