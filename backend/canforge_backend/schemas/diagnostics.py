# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Diagnostics schemas for the virtual UDS-like services (fully simulated)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SERVICES = ("identify", "read_data", "read_dtc")


class ReadRequest(BaseModel):
    """POST /api/v1/diagnostics/read request body.

    ``did`` is required when ``service`` == 'read_data' (validated -> 422).
    """

    model_config = ConfigDict(extra="forbid")

    ecu: str = Field(min_length=1)
    service: Literal["identify", "read_data", "read_dtc"]
    did: str | None = None

    @model_validator(mode="after")
    def _did_required_for_read_data(self) -> ReadRequest:
        if self.service == "read_data" and not self.did:
            raise ValueError("'did' is required when service == 'read_data'")
        return self


class IdentifyResult(BaseModel):
    """Static identity of a virtual ECU (all values are synthetic)."""

    ecu_name: str
    part_number: str
    serial_number: str
    synthetic_vin: str


class IdentifyResponse(BaseModel):
    """identify service response."""

    ecu: str
    service: Literal["identify"]
    result: IdentifyResult


class ReadDataResponse(BaseModel):
    """read_data service response (value is always rendered as a string)."""

    ecu: str
    service: Literal["read_data"]
    did: str
    value: str
    unit: str


class DtcEntry(BaseModel):
    """One diagnostic trouble code (synthetic: code starts with 'CF')."""

    code: str
    status: Literal["active", "passive"]
    description: str


class ReadDtcResponse(BaseModel):
    """read_dtc service response."""

    ecu: str
    service: Literal["read_dtc"]
    dtcs: list[DtcEntry]


class ClearRequest(BaseModel):
    """POST /api/v1/diagnostics/clear request body."""

    model_config = ConfigDict(extra="forbid")

    ecu: str = Field(min_length=1)


class ClearResponse(BaseModel):
    """POST /api/v1/diagnostics/clear response."""

    ecu: str
    cleared: int
    remaining: int
