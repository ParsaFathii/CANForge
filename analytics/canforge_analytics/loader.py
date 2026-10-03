# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Session log loading for the exact export formats written by the CANForge backend.

Supported inputs (matching ``backend/canforge_backend/services/log_store.py``):

- ``.json``  — a ``{"frames": [FRAME, ...]}`` document (the backend JSON export)
- ``.jsonl`` — one FRAME object per line (line-delimited variant of the same shape)
- ``.csv``   — header ``timestamp,channel,direction,can_id,dlc,data_hex`` and one
  row per frame (``can_id`` in decimal, ``data_hex`` uppercase, space separated)
- ``.txt``   — ``<ts> <channel> <direction> <can_id_hex> <dlc> <bytes...>`` lines

Malformed lines or rows are skipped and collected as :class:`LoadWarning`
entries; line-level problems never raise.  File-level problems (missing file,
unexpected CSV header, a JSON document with an unexpected shape) raise
:class:`FileFormatError`.  A completely empty file loads as a valid empty
session.  FRAME objects follow the shared contract shape (``can_id``,
``can_id_hex``, ``extended``, ``dlc``, ``data``, ``data_hex``, ``timestamp``,
``channel``, ``direction``, ``flags.rtr``, ``flags.error``).

Note: the CSV and TXT exports carry no flags, so ``extended``/``rtr``/``error``
default to ``False`` when reading those formats.

This module also loads ECU preset files (the ``demo_vehicle.json`` shape) to
extract the expected transmission periods used by anomaly detection.
"""

from __future__ import annotations

import csv
import io
import json
import math
from dataclasses import dataclass
from pathlib import Path

CAN_ID_MAX = 0x1FFFFFFF
MAX_DLC = 8
DIRECTIONS = ("tx", "rx")
CSV_HEADER = ("timestamp", "channel", "direction", "can_id", "dlc", "data_hex")


class FileFormatError(ValueError):
    """Raised when a file cannot be interpreted as a CANForge log or preset."""


def _is_int(value: object) -> bool:
    """True for real integers (bool is excluded, mirroring strict JSON typing)."""
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True, slots=True)
class FrameRecord:
    """One immutable CAN frame as loaded from a session log."""

    timestamp: float
    can_id: int
    dlc: int
    data: tuple[int, ...]
    channel: int
    direction: str
    extended: bool = False
    rtr: bool = False
    error: bool = False

    @property
    def can_id_hex(self) -> str:
        """CAN identifier in ``0x`` hexadecimal notation (contract style)."""
        return f"0x{self.can_id:x}"

    @property
    def data_hex(self) -> str:
        """Payload as space-separated uppercase hex (contract FRAME shape)."""
        return " ".join(f"{b:02X}" for b in self.data)


@dataclass(frozen=True, slots=True)
class LoadWarning:
    """A skipped malformed line/row, kept for reporting (never fatal)."""

    line: int | None
    message: str

    def __str__(self) -> str:
        prefix = f"line {self.line}: " if self.line is not None else ""
        return f"{prefix}{self.message}"


@dataclass(frozen=True, slots=True)
class LogSession:
    """A loaded session: frames in file order plus collected warnings."""

    source: str
    format: str
    frames: tuple[FrameRecord, ...]
    warnings: tuple[LoadWarning, ...] = ()

    @property
    def is_empty(self) -> bool:
        """True when the session contains no frames."""
        return not self.frames


# ---------------------------------------------------------------------------
# JSON / JSONL parsing
# ---------------------------------------------------------------------------


def _parse_data_hex(text: str) -> list[int]:
    """Parse a space-separated hex payload string into byte values (0..255)."""
    values: list[int] = []
    for token in text.split():
        if not 1 <= len(token) <= 2:
            raise ValueError(f"invalid hex byte {token!r}")
        values.append(int(token, 16))
    return values


def _payload_from_json(obj: dict[str, object], dlc: int) -> tuple[int, ...] | None:
    """Extract the payload of a FRAME dict, padded/truncated to ``dlc`` bytes."""
    values: list[int] | None = None
    raw_data = obj.get("data")
    if isinstance(raw_data, list):
        values = []
        for item in raw_data:
            if not _is_int(item) or not 0 <= item <= 255:
                return None
            values.append(item)
    else:
        raw_hex = obj.get("data_hex")
        if isinstance(raw_hex, str):
            try:
                values = _parse_data_hex(raw_hex)
            except ValueError:
                return None
    if values is None:
        return None
    # FrameOut.build semantics: zero-pad to dlc, truncate anything beyond dlc.
    return tuple(values[i] if i < len(values) else 0 for i in range(dlc))


def _frame_from_json(obj: object) -> tuple[FrameRecord | None, str | None]:
    """Validate one FRAME dict; returns ``(frame, None)`` or ``(None, reason)``."""
    if not isinstance(obj, dict):
        return None, "entry is not a JSON object"
    can_id = obj.get("can_id")
    if not _is_int(can_id) or not 0 <= can_id <= CAN_ID_MAX:
        return None, "missing or invalid 'can_id'"
    dlc = obj.get("dlc")
    if not _is_int(dlc) or not 0 <= dlc <= MAX_DLC:
        return None, "missing or invalid 'dlc'"
    data = _payload_from_json(obj, dlc)
    if data is None:
        return None, "invalid 'data'/'data_hex' payload"
    timestamp = obj.get("timestamp")
    if (
        isinstance(timestamp, bool)
        or not isinstance(timestamp, (int, float))
        or not math.isfinite(timestamp)
    ):
        return None, "missing, non-numeric or non-finite 'timestamp'"
    channel = obj.get("channel", 0)
    if not _is_int(channel) or channel < 0:
        return None, "invalid 'channel'"
    direction = obj.get("direction", "tx")
    if direction not in DIRECTIONS:
        return None, "invalid 'direction'"
    extended = obj.get("extended", False)
    if not isinstance(extended, bool):
        return None, "invalid 'extended'"
    flags = obj.get("flags", {})
    if not isinstance(flags, dict):
        return None, "invalid 'flags'"
    rtr = flags.get("rtr", False)
    error = flags.get("error", False)
    if not isinstance(rtr, bool) or not isinstance(error, bool):
        return None, "invalid 'flags'"
    frame = FrameRecord(
        timestamp=float(timestamp),
        can_id=can_id,
        dlc=dlc,
        data=data,
        channel=channel,
        direction=direction,
        extended=extended,
        rtr=rtr,
        error=error,
    )
    return frame, None


def _load_jsonl(path: Path, text: str) -> LogSession:
    """Parse line-delimited FRAME objects, skipping malformed lines."""
    frames: list[FrameRecord] = []
    warnings: list[LoadWarning] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError as exc:
            warnings.append(LoadWarning(line_no, f"skipped malformed JSON line: {exc.msg}"))
            continue
        frame, reason = _frame_from_json(obj)
        if frame is None:
            assert reason is not None
            warnings.append(LoadWarning(line_no, f"skipped invalid frame: {reason}"))
        else:
            frames.append(frame)
    return LogSession(str(path), "jsonl", tuple(frames), tuple(warnings))


def _load_json_family(path: Path, text: str, empty_format: str = "json") -> LogSession:
    """Load a JSON document export, falling back to JSONL for line-delimited files."""
    if not text.strip():
        return LogSession(str(path), empty_format, (), ())
    try:
        doc = json.loads(text)
    except json.JSONDecodeError:
        return _load_jsonl(path, text)

    if isinstance(doc, dict) and "frames" in doc:
        entries: object = doc["frames"]
        if not isinstance(entries, list):
            raise FileFormatError(
                f"{path}: 'frames' must be a list, got {type(entries).__name__}"
            )
    elif isinstance(doc, list):
        entries = doc
    elif isinstance(doc, dict) and "can_id" in doc:
        entries = [doc]
    else:
        raise FileFormatError(
            f"{path}: JSON document is not a CANForge log "
            "(expected an object with a 'frames' list)"
        )
    assert isinstance(entries, list)
    frames: list[FrameRecord] = []
    warnings: list[LoadWarning] = []
    for index, entry in enumerate(entries, start=1):
        frame, reason = _frame_from_json(entry)
        if frame is None:
            assert reason is not None
            warnings.append(LoadWarning(None, f"skipped invalid frame #{index}: {reason}"))
        else:
            frames.append(frame)
    return LogSession(str(path), "json", tuple(frames), tuple(warnings))


# ---------------------------------------------------------------------------
# CSV / TXT parsing
# ---------------------------------------------------------------------------


def _frame_from_csv_row(row: list[str]) -> tuple[FrameRecord | None, str | None]:
    """Validate one CSV data row; returns ``(frame, None)`` or ``(None, reason)``."""
    if len(row) != len(CSV_HEADER):
        return None, f"expected {len(CSV_HEADER)} fields, found {len(row)}"
    ts_text, channel_text, direction, can_id_text, dlc_text, data_hex = row
    try:
        timestamp = float(ts_text)
    except ValueError:
        return None, f"invalid timestamp {ts_text!r}"
    if not math.isfinite(timestamp):
        return None, "non-finite timestamp"
    try:
        channel = int(channel_text)
    except ValueError:
        return None, f"invalid channel {channel_text!r}"
    if channel < 0:
        return None, "negative channel"
    if direction not in DIRECTIONS:
        return None, f"invalid direction {direction!r}"
    try:
        can_id = int(can_id_text)
    except ValueError:
        return None, f"invalid can_id {can_id_text!r}"
    if not 0 <= can_id <= CAN_ID_MAX:
        return None, f"can_id {can_id} out of range"
    try:
        dlc = int(dlc_text)
    except ValueError:
        return None, f"invalid dlc {dlc_text!r}"
    if not 0 <= dlc <= MAX_DLC:
        return None, f"dlc {dlc} out of range"
    try:
        values = _parse_data_hex(data_hex)
    except ValueError as exc:
        return None, str(exc)
    if len(values) != dlc:
        return None, f"data_hex has {len(values)} bytes but dlc is {dlc}"
    frame = FrameRecord(
        timestamp=timestamp,
        can_id=can_id,
        dlc=dlc,
        data=tuple(values),
        channel=channel,
        direction=direction,
    )
    return frame, None


def _load_csv(path: Path, text: str) -> LogSession:
    """Parse the backend CSV export (header + one row per frame)."""
    rows = list(csv.reader(io.StringIO(text)))
    header_index: int | None = None
    for index, row in enumerate(rows):
        if not row or all(cell == "" for cell in row):
            continue
        if tuple(cell.strip() for cell in row) != CSV_HEADER:
            raise FileFormatError(
                f"{path}: unexpected CSV header {row!r} (expected {list(CSV_HEADER)})"
            )
        header_index = index
        break
    if header_index is None:
        return LogSession(str(path), "csv", (), ())
    frames: list[FrameRecord] = []
    warnings: list[LoadWarning] = []
    for row_no, row in enumerate(rows[header_index + 1 :], start=header_index + 2):
        if not row or all(cell == "" for cell in row):
            continue
        frame, reason = _frame_from_csv_row(row)
        if frame is None:
            assert reason is not None
            warnings.append(LoadWarning(row_no, f"skipped malformed CSV row: {reason}"))
        else:
            frames.append(frame)
    return LogSession(str(path), "csv", tuple(frames), tuple(warnings))


def _load_txt(path: Path, text: str) -> LogSession:
    """Parse the backend TXT export (one whitespace-separated line per frame)."""
    frames: list[FrameRecord] = []
    warnings: list[LoadWarning] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        tokens = line.split()
        if not tokens:
            continue
        reason: str | None = None
        frame: FrameRecord | None = None
        if len(tokens) < 5:
            reason = f"expected at least 5 fields, found {len(tokens)}"
        else:
            try:
                timestamp = float(tokens[0])
                channel = int(tokens[1])
                can_id = int(tokens[3], 16)
                dlc = int(tokens[4])
            except ValueError as exc:
                reason = f"invalid numeric field: {exc}"
            else:
                values: list[int] | None
                try:
                    values = _parse_data_hex(" ".join(tokens[5:]))
                except ValueError as exc:
                    reason = str(exc)
                    values = None
                if reason is None and values is not None:
                    if channel < 0:
                        reason = "negative channel"
                    elif not 0 <= can_id <= CAN_ID_MAX:
                        reason = f"can_id {can_id} out of range"
                    elif not 0 <= dlc <= MAX_DLC:
                        reason = f"dlc {dlc} out of range"
                    elif len(values) != dlc:
                        reason = f"payload has {len(values)} bytes but dlc is {dlc}"
                    elif tokens[2] not in DIRECTIONS:
                        reason = f"invalid direction {tokens[2]!r}"
                    elif not math.isfinite(timestamp):
                        reason = "non-finite timestamp"
                    else:
                        frame = FrameRecord(
                            timestamp=timestamp,
                            can_id=can_id,
                            dlc=dlc,
                            data=tuple(values),
                            channel=channel,
                            direction=tokens[2],
                        )
        if frame is None:
            assert reason is not None
            warnings.append(LoadWarning(line_no, f"skipped malformed TXT line: {reason}"))
        else:
            frames.append(frame)
    return LogSession(str(path), "txt", tuple(frames), tuple(warnings))


def load_session(path: str | Path) -> LogSession:
    """Load a CANForge session log (dispatches on file extension).

    ``.csv`` and ``.txt`` use their dedicated parsers; every other extension
    (including ``.json`` and ``.jsonl``) uses content sniffing: a whole-document
    JSON parse is attempted first, falling back to line-delimited parsing.
    """
    file_path = Path(path)
    if not file_path.is_file():
        raise FileFormatError(f"log file not found: {file_path}")
    try:
        text = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise FileFormatError(f"cannot read log file {file_path}: {exc}") from exc
    suffix = file_path.suffix.lower()
    if suffix == ".csv":
        return _load_csv(file_path, text)
    if suffix == ".txt":
        return _load_txt(file_path, text)
    return _load_json_family(file_path, text, empty_format="jsonl" if suffix == ".jsonl" else "json")


# ---------------------------------------------------------------------------
# ECU preset loading (expected periods for anomaly detection)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class PeriodicSpec:
    """One periodic transmission declared by a preset ECU."""

    ecu: str
    can_id: int
    dlc: int
    period_ms: int
    pattern: str


@dataclass(frozen=True, slots=True)
class Preset:
    """A validated simulation preset (buses, ECUs and periodic messages)."""

    name: str
    buses: tuple[tuple[str, int], ...]
    ecus: tuple[tuple[str, str, int], ...]  # (name, bus, base_can_id)
    periodic: tuple[PeriodicSpec, ...]
    periods: dict[int, float]  # can_id -> period in seconds (first declaration wins)

    def period_ms(self, can_id: int) -> int | None:
        """Expected period of a CAN identifier in milliseconds, if declared."""
        period = self.periods.get(can_id)
        return None if period is None else round(period * 1000.0)


def _require(condition: bool, message: str) -> None:
    """Raise :class:`FileFormatError` when a preset structural check fails."""
    if not condition:
        raise FileFormatError(message)


def load_preset(path: str | Path) -> Preset:
    """Load and validate an ECU preset JSON file (``demo_vehicle.json`` shape).

    Validation mirrors the backend preset loader, except that pattern names are
    only required to be non-empty strings (analytics is pattern-agnostic).
    """
    file_path = Path(path)
    if not file_path.is_file():
        raise FileFormatError(f"preset file not found: {file_path}")
    try:
        raw = json.loads(file_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise FileFormatError(f"preset {file_path} is not valid JSON: {exc}") from exc
    _require(isinstance(raw, dict), f"preset {file_path}: top level must be an object")
    _require(
        isinstance(raw.get("buses"), list) and raw["buses"],
        f"preset {file_path}: 'buses' must be a non-empty list",
    )
    _require(isinstance(raw.get("ecus"), list), f"preset {file_path}: 'ecus' must be a list")

    buses: list[tuple[str, int]] = []
    seen_buses: set[str] = set()
    for entry in raw["buses"]:
        _require(isinstance(entry, dict), f"preset {file_path}: bus entries must be objects")
        name = entry.get("name")
        bitrate = entry.get("bitrate")
        _require(
            isinstance(name, str) and name,
            f"preset {file_path}: bus 'name' must be a non-empty string",
        )
        _require(
            isinstance(bitrate, int) and not isinstance(bitrate, bool) and 1 <= bitrate <= 8_000_000,
            f"bus {name!r}: invalid bitrate {bitrate}",
        )
        _require(name not in seen_buses, f"preset {file_path}: duplicate bus name {name!r}")
        seen_buses.add(name)
        buses.append((name, bitrate))

    ecus: list[tuple[str, str, int]] = []
    periodic: list[PeriodicSpec] = []
    periods: dict[int, float] = {}
    seen_ecus: set[str] = set()
    for entry in raw["ecus"]:
        _require(isinstance(entry, dict), f"preset {file_path}: ECU entries must be objects")
        name = entry.get("name")
        bus = entry.get("bus")
        base = entry.get("base_can_id")
        _require(
            isinstance(name, str) and name,
            f"preset {file_path}: ECU 'name' must be a non-empty string",
        )
        _require(isinstance(bus, str) and bus in seen_buses, f"ECU {name!r}: unknown bus {bus!r}")
        _require(
            isinstance(base, int) and not isinstance(base, bool) and 0 <= base <= CAN_ID_MAX,
            f"ECU {name!r}: invalid base_can_id {base}",
        )
        _require(name not in seen_ecus, f"preset {file_path}: duplicate ECU name {name!r}")
        seen_ecus.add(name)
        ecus.append((name, bus, base))
        messages = entry.get("periodic", [])
        _require(
            isinstance(messages, list),
            f"ECU {name!r}: 'periodic' must be a list",
        )
        for message in messages:
            _require(
                isinstance(message, dict),
                f"ECU {name!r}: periodic entries must be objects",
            )
            can_id = message.get("can_id")
            dlc = message.get("dlc")
            period_ms = message.get("period_ms")
            pattern = message.get("pattern")
            _require(
                isinstance(can_id, int) and not isinstance(can_id, bool) and 0 <= can_id <= CAN_ID_MAX,
                f"ECU {name!r}: invalid can_id {can_id}",
            )
            _require(
                isinstance(dlc, int) and not isinstance(dlc, bool) and 0 <= dlc <= MAX_DLC,
                f"ECU {name!r}: invalid dlc {dlc}",
            )
            _require(
                isinstance(period_ms, int) and not isinstance(period_ms, bool) and period_ms >= 1,
                f"ECU {name!r}: invalid period_ms {period_ms}",
            )
            _require(
                isinstance(pattern, str) and pattern,
                f"ECU {name!r}: 'pattern' must be a non-empty string",
            )
            periodic.append(
                PeriodicSpec(ecu=name, can_id=can_id, dlc=dlc, period_ms=period_ms, pattern=pattern)
            )
            periods.setdefault(can_id, period_ms / 1000.0)

    return Preset(
        name=str(raw.get("name", file_path.stem)),
        buses=tuple(buses),
        ecus=tuple(ecus),
        periodic=tuple(periodic),
        periods=periods,
    )
