# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Signal schemas: DBC-like definitions plus decode request/response shapes."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

BYTE_ORDERS = ("intel", "motorola")


class SignalDefinition(BaseModel):
    """A single signal inside a message (DBC-like JSON entry).

    Validation (from the shared contract):
    - ``bit_length``: 1..64 (0 rejected)
    - ``intel``: ``start_bit + bit_length`` must stay within 64
    - ``byte_order``: 'intel' or 'motorola'
    - ``scale``/``offset``: numeric
    """

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    start_bit: int = Field(ge=0, le=63)
    bit_length: int = Field(ge=1, le=64)
    byte_order: Literal["intel", "motorola"]
    is_signed: bool = False
    scale: float = Field(default=1.0)
    offset: float = Field(default=0.0)
    minimum: float | None = None
    maximum: float | None = None
    unit: str = ""

    @field_validator("scale", "offset", mode="before")
    @classmethod
    def _numeric(cls, value: Any) -> float:
        if isinstance(value, bool):
            raise ValueError("must be numeric")
        if isinstance(value, (int, float)):
            return float(value)
        raise ValueError("must be numeric")

    @model_validator(mode="after")
    def _check_ranges(self) -> SignalDefinition:
        if self.byte_order == "intel" and self.start_bit + self.bit_length > 64:
            raise ValueError(
                f"intel signal {self.name!r}: start_bit {self.start_bit} + bit_length "
                f"{self.bit_length} exceeds 64 bits"
            )
        return self


class MessageDefinition(BaseModel):
    """A message (CAN identifier + signal list) from the DBC-like JSON database."""

    model_config = ConfigDict(extra="forbid")

    can_id: int = Field(ge=0, le=0x1FFFFFFF)
    name: str = Field(min_length=1)
    length: int = Field(ge=1, le=8)
    signals: list[SignalDefinition] = Field(min_length=1)

    @field_validator("signals")
    @classmethod
    def _unique_names(cls, signals: list[SignalDefinition]) -> list[SignalDefinition]:
        names = [s.name for s in signals]
        if len(names) != len(set(names)):
            duplicates = sorted({n for n in names if names.count(n) > 1})
            raise ValueError(f"duplicate signal names in message: {duplicates}")
        return signals

    @model_validator(mode="after")
    def _check_length(self) -> MessageDefinition:
        if not 1 <= self.length <= 8:
            raise ValueError(f"message {self.name!r}: length must be 1..8")
        return self


class SignalDatabaseOut(BaseModel):
    """GET /api/v1/signals response payload."""

    namespace: str
    messages: list[MessageDefinition]


class DecodeRequest(BaseModel):
    """POST /api/v1/signals/decode request body."""

    can_id: int = Field(ge=0, le=0x1FFFFFFF)
    data: list[int] = Field(min_length=0, max_length=8)

    @field_validator("data")
    @classmethod
    def _byte_range(cls, values: list[int]) -> list[int]:
        for value in values:
            if not 0 <= value <= 255:
                raise ValueError(f"data byte {value} out of range 0..255")
        return values


class DecodedSignal(BaseModel):
    """One decoded signal in a DecodeResponse."""

    name: str
    raw_value: int
    physical_value: float
    unit: str
    in_range: bool


class DecodeResponse(BaseModel):
    """POST /api/v1/signals/decode response."""

    message: str
    signals: list[DecodedSignal]
