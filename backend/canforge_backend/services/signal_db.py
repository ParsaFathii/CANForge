# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Signal database: DBC-like JSON loading, validation and decoding.

Decode rules (from the shared contract):
- ``physical = raw * scale + offset``
- ``in_range`` = minimum <= physical <= maximum (when both bounds are present)
- ``intel``: start_bit counts from the LSB of byte 0 upward (little-endian,
  contiguous DBC bit numbers ``start_bit .. start_bit + bit_length - 1``)
- ``motorola``: start_bit is the MSB position in standard DBC numbering
  (sawtooth: bits descend within a byte, then continue at the MSB of the
  next byte on the wire)
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from ..schemas.signals import DecodedSignal, DecodeRequest, MessageDefinition, SignalDefinition


class SignalValidationError(ValueError):
    """Raised when a DBC-like definition file is invalid."""


@dataclass(frozen=True, slots=True)
class DecodedMessage:
    """Result of decoding one frame against the database."""

    message_name: str
    signals: tuple[DecodedSignal, ...]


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
    lives at byte ``b + (j + k) // 8``... computed via the classic sawtooth:
    for ``k <= j``: byte ``b``, position ``j - k``; afterwards the bits restart
    at the MSB (position 7) of each following byte.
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


class SignalDatabase:
    """In-memory DBC-like signal database with validation and decoding."""

    def __init__(self, namespace: str, messages: list[MessageDefinition]) -> None:
        """Build the database from validated message definitions."""
        self.namespace = namespace
        self._messages: dict[int, MessageDefinition] = {}
        seen: set[int] = set()
        for message in messages:
            if message.can_id in seen:
                raise SignalValidationError(
                    f"duplicate message can_id 0x{message.can_id:x} ({message.name})"
                )
            seen.add(message.can_id)
            self._messages[message.can_id] = message

    @classmethod
    def from_file(cls, path: str | Path) -> SignalDatabase:
        """Load and validate a DBC-like JSON file (raises SignalValidationError)."""
        file_path = Path(path)
        if not file_path.is_file():
            raise SignalValidationError(f"signal database file not found: {file_path}")
        try:
            raw = json.loads(file_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise SignalValidationError(
                f"signal database {file_path} is not valid JSON: {exc}"
            ) from exc
        if not isinstance(raw, dict):
            raise SignalValidationError(f"signal database {file_path}: top level must be an object")

        messages: list[MessageDefinition] = []
        raw_messages = raw.get("messages")
        if not isinstance(raw_messages, list) or not raw_messages:
            raise SignalValidationError(
                f"signal database {file_path}: 'messages' must be a non-empty list"
            )
        for i, entry in enumerate(raw_messages):
            if not isinstance(entry, dict):
                raise SignalValidationError(
                    f"signal database {file_path}: message #{i} must be an object"
                )
            try:
                messages.append(MessageDefinition.model_validate(entry))
            except Exception as exc:  # pydantic validation errors wrapped with context
                raise SignalValidationError(f"invalid message #{i}: {exc}") from exc

        namespace = raw.get("namespace", "CANForge")
        if not isinstance(namespace, str) or not namespace:
            raise SignalValidationError(
                f"signal database {file_path}: 'namespace' must be a non-empty string"
            )
        return cls(namespace=namespace, messages=messages)

    # -- queries -------------------------------------------------------------

    @property
    def messages(self) -> list[MessageDefinition]:
        """All message definitions ordered by can_id."""
        return [self._messages[key] for key in sorted(self._messages)]

    def message_names(self) -> list[str]:
        """Names of all defined messages."""
        return [m.name for m in self.messages]

    def has_message(self, can_id: int) -> bool:
        """True when the CAN identifier has a message definition."""
        return can_id in self._messages

    def decode_request(self, request: DecodeRequest) -> DecodedMessage:
        """Decode a DecodeRequest payload; unknown can_id raises KeyError."""
        return self.decode(request.can_id, request.data)

    def decode(self, can_id: int, data: list[int] | tuple[int, ...]) -> DecodedMessage:
        """Decode a payload for a known can_id (unknown can_id raises KeyError)."""
        message = self._messages.get(can_id)
        if message is None:
            raise KeyError(can_id)
        padded = bytes(bytearray(data).ljust(8, b"\x00")[:8])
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

    def signal_by_name(self, can_id: int, signal_name: str) -> SignalDefinition | None:
        """Look up one signal definition inside a message (None when absent)."""
        message = self._messages.get(can_id)
        if message is None:
            return None
        for signal in message.signals:
            if signal.name == signal_name:
                return signal
        return None
