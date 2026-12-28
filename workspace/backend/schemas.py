# SPDX-License-Identifier: MIT
"""Wire schemas for the buoy console API (initial workspace state).

Known drift versus the React client contract in instruction.md: fields are
snake_case, cell_volts is serialized as a string, and serviced_at carries no
timezone designator.
"""

from __future__ import annotations

from pydantic import BaseModel


class BuoyOut(BaseModel):
    id: int
    code: str
    sector: str
    buoy_state: str
    cell_volts: str
    serviced_at: str
    version: int


class BuoyPage(BaseModel):
    items: list[BuoyOut]
    offset: int
    limit: int
    total_count: int


class SwapIn(BaseModel):
    cell_volts: float
    serviced_at: str
    note: str | None = None


class BeaconRowsIn(BaseModel):
    rows: list[dict]
