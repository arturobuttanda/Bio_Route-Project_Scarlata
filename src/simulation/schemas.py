"""Contratos para evaluar corredores bajo contingencias viales."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EdgeRef = tuple[int, int, int | str]


class EdgeRestriction(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)

    edge: EdgeRef
    reason: str = Field(min_length=1)
    closed: bool = False
    time_multiplier: float = Field(default=1.0, ge=1.0)


class Scenario(BaseModel):
    model_config = ConfigDict(frozen=True)

    scenario_id: str = Field(min_length=1)
    restrictions: tuple[EdgeRestriction, ...] = ()


class Corridor(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)

    corridor_id: str = Field(min_length=1)
    origin_node: int
    destination_node: int
    demand_weight: float = Field(default=1.0, gt=0)


class CorridorResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    corridor_id: str
    scenario_id: str
    status: Literal["feasible", "no_reference", "disconnected", "over_limit"]
    reference_time_s: float | None = None
    max_time_s: float | None = None
    scenario_time_s: float | None = None
    edges: tuple[EdgeRef, ...] = ()
