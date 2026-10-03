# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Frame schemas: inbound validation (POST /frames) and the contract FRAME shape."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

CAN_ID_MAX = 0x1FFFFFFF
CAN_ID_MAX_STANDARD = 0x7FF


class FrameIn(BaseModel):
    """Request body for POST /api/v1/frames.

    Validation (violations -> FastAPI 422):
    - ``can_id``: 0..0x1FFFFFFF and <= 0x7FF when ``extended`` is false
    - ``dlc``: 0..8
    - ``data``: length == dlc, each value 0..255
    """

    model_config = ConfigDict(extra="forbid")

    bus: str = Field(min_length=1, description="Target virtual bus name, e.g. 'sim_bus_1'")
    can_id: int = Field(ge=0, le=CAN_ID_MAX, description="CAN identifier (0..0x1FFFFFFF)")
    dlc: int = Field(ge=0, le=8, description="Data length code (0..8)")
    data: list[Annotated[int, Field(ge=0, le=255)]] = Field(
        description="Payload bytes; length must equal dlc, each value 0..255"
    )
    extended: bool = Field(default=False, description="True for a 29-bit (extended) identifier")
    direction: Literal["tx", "rx"] = Field(default="tx", description="Frame direction")

    @model_validator(mode="after")
    def _check_consistency(self) -> FrameIn:
        if len(self.data) != self.dlc:
            raise ValueError(f"data length ({len(self.data)}) must equal dlc ({self.dlc})")
        if not self.extended and self.can_id > CAN_ID_MAX_STANDARD:
            raise ValueError(
                f"can_id {self.can_id} exceeds the 11-bit maximum 0x7FF for standard frames "
                "(set extended=true for 29-bit identifiers)"
            )
        return self


class FrameFlags(BaseModel):
    """Frame flags sub-object of the FRAME contract shape."""

    rtr: bool = False
    error: bool = False


class FrameOut(BaseModel):
    """The FRAME contract shape returned by the API and the WebSocket frames channel."""

    model_config = ConfigDict(extra="forbid")

    can_id: int
    can_id_hex: str
    extended: bool
    dlc: int
    data: list[int]
    data_hex: str
    timestamp: float
    channel: int
    direction: Literal["tx", "rx"]
    flags: FrameFlags = Field(default_factory=FrameFlags)

    @classmethod
    def build(
        cls,
        can_id: int,
        dlc: int,
        data: list[int] | tuple[int, ...],
        timestamp: float,
        channel: int,
        direction: str,
        extended: bool = False,
        rtr: bool = False,
        error: bool = False,
    ) -> FrameOut:
        """Build a FrameOut from raw values (zero-pads data to dlc length)."""
        payload = [data[i] if i < len(data) else 0 for i in range(dlc)]
        return cls(
            can_id=can_id,
            can_id_hex=f"0x{can_id:x}",
            extended=extended,
            dlc=dlc,
            data=payload,
            data_hex=" ".join(f"{b:02X}" for b in payload),
            timestamp=round(timestamp, 3),
            channel=channel,
            direction=direction,  # type: ignore[arg-type]
            flags=FrameFlags(rtr=rtr, error=error),
        )
