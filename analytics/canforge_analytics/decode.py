# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""DBC-like signal database: JSON loading, validation and frame decoding.

The decode semantics are mirrored one-to-one from the backend service
(``backend/canforge_backend/services/signal_db.py``) so that both produce
identical values:

- ``physical = raw * scale + offset``
- ``in_range`` = ``minimum <= physical <= maximum`` (when both bounds exist)
- ``intel``: ``start_bit`` counts from the LSB of byte 0 upward — contiguous
  little-endian DBC bit numbers ``start_bit .. start_bit + bit_length - 1``
- ``motorola``: ``start_bit`` is the MSB position in standard DBC numbering
  (sawtooth: bits descend within a byte, then restart at the MSB of the next
  byte on the wire)
- signed signals are sign-extended from ``bit_length`` bits (two's complement)

Rejected definitions (same rules as the backend): ``bit_length`` 0 or > 64,
``start_bit`` outside 0..63, intel signals spanning beyond bit 64, unknown
``byte_order``, non-numeric ``scale``/``offset``, duplicate signal names in a
message, duplicate message ``can_id``, message ``length`` outside 1..8, and a
missing/empty ``messages`` list.  Unknown extra keys are tolerated (the task
contract lists the rejections above; the analytics reader stays permissive).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

BYTE_ORDERS = ("intel", "motorola")
CAN_ID_MAX = 0x1FFFFFFF
MAX_MESSAGE_LENGTH = 8
MAX_BITS = 64


class SignalDatabaseError(ValueError):
    """Raised when a DBC-like definition file is invalid."""


def _is_int(value: object) -> bool:
    """True for real integers (bool is excluded)."""
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: object) -> bool:
    """True for real numbers (bool is excluded, mirroring backend validation)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _extract_intel(data: bytes, start_bit: int, bit_length: int) -> int:
    """Extract a little-endian (intel) bit field from an 8-byte payload."""
    value = 0
    for i in range(bit_length):
        pos = start_bit + i
        byte_index, bit_index = pos // 8, pos % 8
        bit = (data[byte_index] >> bit_index) & 1 if byte_index < len(data) else 0
        value |= bit << i
    return value


def _extract_motorola(data: bytes, start_bit: int, bit_length: int) -> int:
    """Extract a big-endian (motorola) bit field using standard DBC numbering.

    The start bit is the signal MSB (byte ``b = start_bit // 8``, within-byte
    position ``j = start_bit % 8`` counting from the LSB). Bit ``k`` (0 = MSB)
    is placed with the classic sawtooth: for ``k <= j`` it lives at byte ``b``,
    position ``j - k``; afterwards the bits restart at the MSB (position 7) of
    each following byte.
    """
    b, j = start_bit // 8, start_bit % 8
    value = 0
    for k in range(bit_length):
        if k <= j:
            byte_index, bit_index = b, j - k
        else:
            rest = k - (j + 1)
            byte_index, bit_index = b + 1 + rest // 8, 7 - (rest % 8)
        bit = (data[byte_index] >> bit_index) & 1 if byte_index < len(data) else 0
        value = (value << 1) | bit
    return value


def _apply_signedness(raw: int, bit_length: int, is_signed: bool) -> int:
    """Interpret the raw bit field as signed two's complement when needed."""
    if not is_signed:
        return raw
    sign_bit = 1 << (bit_length - 1)
    return raw - (1 << bit_length) if raw & sign_bit else raw


@dataclass(frozen=True, slots=True)
class SignalDefinition:
    """A single signal inside a message (DBC-like JSON entry)."""

    name: str
    start_bit: int
    bit_length: int
    byte_order: str
    is_signed: bool
    scale: float
    offset: float
    minimum: float | None
    maximum: float | None
    unit: str


@dataclass(frozen=True, slots=True)
class MessageDefinition:
    """A message (CAN identifier + signal list) from the DBC-like database."""

    can_id: int
    name: str
    length: int
    signals: tuple[SignalDefinition, ...]


@dataclass(frozen=True, slots=True)
class DecodedSignal:
    """One decoded signal value (backend DecodeResponse entry shape)."""

    name: str
    raw_value: int
    physical_value: float
    unit: str
    in_range: bool


@dataclass(frozen=True, slots=True)
class DecodedMessage:
    """Result of decoding one frame against the database."""

    message_name: str
    signals: tuple[DecodedSignal, ...]


def _signal_from_dict(entry: object, context: str) -> SignalDefinition:
    """Validate and convert one raw signal definition."""
    if not isinstance(entry, dict):
        raise SignalDatabaseError(f"{context}: signal entries must be objects")
    name = entry.get("name")
    if not isinstance(name, str) or not name:
        raise SignalDatabaseError(f"{context}: signal 'name' must be a non-empty string")
    start_bit = entry.get("start_bit")
    if not _is_int(start_bit) or not 0 <= start_bit <= 63:
        raise SignalDatabaseError(f"signal {name!r}: start_bit {start_bit} out of range 0..63")
    bit_length = entry.get("bit_length")
    if not _is_int(bit_length) or not 1 <= bit_length <= MAX_BITS:
        raise SignalDatabaseError(f"signal {name!r}: bit_length {bit_length} out of range 1..64")
    byte_order = entry.get("byte_order")
    if byte_order not in BYTE_ORDERS:
        raise SignalDatabaseError(
            f"signal {name!r}: unknown byte_order {byte_order!r} (expected 'intel'|'motorola')"
        )
    if byte_order == "intel" and start_bit + bit_length > MAX_BITS:
        raise SignalDatabaseError(
            f"intel signal {name!r}: start_bit {start_bit} + bit_length {bit_length} "
            f"exceeds 64 bits"
        )
    is_signed = entry.get("is_signed", False)
    if not isinstance(is_signed, bool):
        raise SignalDatabaseError(f"signal {name!r}: 'is_signed' must be a boolean")
    scale = entry.get("scale", 1.0)
    offset = entry.get("offset", 0.0)
    if not _is_number(scale):
        raise SignalDatabaseError(f"signal {name!r}: 'scale' must be numeric")
    if not _is_number(offset):
        raise SignalDatabaseError(f"signal {name!r}: 'offset' must be numeric")
    minimum = entry.get("minimum")
    maximum = entry.get("maximum")
    if minimum is not None and not _is_number(minimum):
        raise SignalDatabaseError(f"signal {name!r}: 'minimum' must be numeric or null")
    if maximum is not None and not _is_number(maximum):
        raise SignalDatabaseError(f"signal {name!r}: 'maximum' must be numeric or null")
    unit = entry.get("unit", "")
    if not isinstance(unit, str):
        raise SignalDatabaseError(f"signal {name!r}: 'unit' must be a string")
    return SignalDefinition(
        name=name,
        start_bit=start_bit,
        bit_length=bit_length,
        byte_order=str(byte_order),
        is_signed=is_signed,
        scale=float(scale),
        offset=float(offset),
        minimum=None if minimum is None else float(minimum),
        maximum=None if maximum is None else float(maximum),
        unit=unit,
    )


def _message_from_dict(entry: object, index: int) -> MessageDefinition:
    """Validate and convert one raw message definition."""
    if not isinstance(entry, dict):
        raise SignalDatabaseError(f"invalid message #{index}: entry must be an object")
    can_id = entry.get("can_id")
    if not _is_int(can_id) or not 0 <= can_id <= CAN_ID_MAX:
        raise SignalDatabaseError(f"invalid message #{index}: can_id {can_id} out of range")
    name = entry.get("name")
    if not isinstance(name, str) or not name:
        raise SignalDatabaseError(f"invalid message #{index}: 'name' must be a non-empty string")
    length = entry.get("length")
    if not _is_int(length) or not 1 <= length <= MAX_MESSAGE_LENGTH:
        raise SignalDatabaseError(f"message {name!r}: length must be 1..8, got {length}")
    raw_signals = entry.get("signals")
    if not isinstance(raw_signals, list) or not raw_signals:
        raise SignalDatabaseError(f"message {name!r}: 'signals' must be a non-empty list")
    signals: list[SignalDefinition] = []
    for raw_signal in raw_signals:
        signals.append(_signal_from_dict(raw_signal, f"message {name!r}"))
    names = [signal.name for signal in signals]
    if len(names) != len(set(names)):
        duplicates = sorted({n for n in names if names.count(n) > 1})
        raise SignalDatabaseError(
            f"message {name!r}: duplicate signal names in message: {duplicates}"
        )
    return MessageDefinition(can_id=can_id, name=name, length=length, signals=tuple(signals))


class SignalDatabase:
    """In-memory DBC-like signal database with validation and decoding."""

    def __init__(self, namespace: str, messages: Sequence[MessageDefinition]) -> None:
        """Build the database from validated message definitions."""
        self.namespace = namespace
        self._messages: dict[int, MessageDefinition] = {}
        seen: set[int] = set()
        for message in messages:
            if message.can_id in seen:
                raise SignalDatabaseError(
                    f"duplicate message can_id 0x{message.can_id:x} ({message.name})"
                )
            seen.add(message.can_id)
            self._messages[message.can_id] = message

    @classmethod
    def from_dict(cls, raw: object, source: str = "<dict>") -> SignalDatabase:
        """Build a database from an already-parsed JSON object."""
        if not isinstance(raw, dict):
            raise SignalDatabaseError(f"signal database {source}: top level must be an object")
        raw_messages = raw.get("messages")
        if not isinstance(raw_messages, list) or not raw_messages:
            raise SignalDatabaseError(
                f"signal database {source}: 'messages' must be a non-empty list"
            )
        messages = [_message_from_dict(entry, i) for i, entry in enumerate(raw_messages)]
        namespace = raw.get("namespace", "CANForge")
        if not isinstance(namespace, str) or not namespace:
            raise SignalDatabaseError(
                f"signal database {source}: 'namespace' must be a non-empty string"
            )
        return cls(namespace=namespace, messages=messages)

    @classmethod
    def from_file(cls, path: str | Path) -> SignalDatabase:
        """Load and validate a DBC-like JSON file (raises SignalDatabaseError)."""
        file_path = Path(path)
        if not file_path.is_file():
            raise SignalDatabaseError(f"signal database file not found: {file_path}")
        try:
            raw = json.loads(file_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise SignalDatabaseError(
                f"signal database {file_path} is not valid JSON: {exc}"
            ) from exc
        return cls.from_dict(raw, source=str(file_path))

    # -- queries -------------------------------------------------------------

    @property
    def messages(self) -> list[MessageDefinition]:
        """All message definitions ordered by can_id."""
        return [self._messages[key] for key in sorted(self._messages)]

    def message_names(self) -> list[str]:
        """Names of all defined messages."""
        return [message.name for message in self.messages]

    def has_message(self, can_id: int) -> bool:
        """True when the CAN identifier has a message definition."""
        return can_id in self._messages

    def message_for(self, can_id: int) -> MessageDefinition | None:
        """The message definition for a CAN identifier (None when absent)."""
        return self._messages.get(can_id)

    def decode(self, can_id: int, data: Sequence[int]) -> DecodedMessage:
        """Decode a payload for a known can_id (unknown can_id raises KeyError).

        The payload is zero-padded to 8 bytes and truncated beyond 8 bytes,
        exactly like the backend decoder.  Byte values must be 0..255.
        """
        message = self._messages.get(can_id)
        if message is None:
            raise KeyError(can_id)
        try:
            padded = bytes(bytearray(data).ljust(8, b"\x00")[:8])
        except (TypeError, ValueError) as exc:
            raise SignalDatabaseError(
                f"payload for 0x{can_id:x} must contain byte values 0..255: {exc}"
            ) from exc
        signals: list[DecodedSignal] = []
        for signal in message.signals:
            if signal.byte_order == "intel":
                raw = _extract_intel(padded, signal.start_bit, signal.bit_length)
            else:
                raw = _extract_motorola(padded, signal.start_bit, signal.bit_length)
            raw = _apply_signedness(raw, signal.bit_length, signal.is_signed)
            physical = raw * signal.scale + signal.offset
            in_range = True
            if signal.minimum is not None and signal.maximum is not None:
                in_range = signal.minimum <= physical <= signal.maximum
            signals.append(
                DecodedSignal(
                    name=signal.name,
                    raw_value=raw,
                    physical_value=physical,
                    unit=signal.unit,
                    in_range=in_range,
                )
            )
        return DecodedMessage(message_name=message.name, signals=tuple(signals))
