# CANForge

**CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory**

CANForge is a professional open-source platform for learning, simulating, analyzing and
testing Controller Area Network (CAN) communication in an educational and engineering
environment. It is a **simulation and laboratory tool**: it does not control real vehicles.

> CANForge is original software created by Parsa Fathi and released under the
> Apache License 2.0. Copyright © 2026 Parsa Fathi.

- Languages: English | [فارسی](docs/fa/README_FA.md)
- License: [Apache-2.0](LICENSE)
- Status: under active construction — full documentation, screenshots and quick-start
  guides are being added in this repository.

## Architecture (conceptual)

```
C / Embedded Protocol Layer
        |
        v
C++ Native CAN Engine
        |
        +----------------------+
        |                      |
        v                      v
   Python API          Local Simulation
        |
        +-------------+-------------+
        |                           |
        v                           v
  Web Dashboard               Mobile Clients
  TypeScript/React            Flutter / Kotlin
```

## Safety notice

CANForge simulates CAN traffic and virtual ECUs for educational purposes. It must not be
used to bypass safety controls or to manipulate real vehicles in unsafe ways. See
[SECURITY.md](SECURITY.md).
