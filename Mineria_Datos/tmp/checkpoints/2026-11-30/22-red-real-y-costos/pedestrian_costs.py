"""Impedancias peatonales experimentales derivadas de longitud y tags OSM."""

from __future__ import annotations

from math import isfinite
from typing import Any

import networkx as nx
from pydantic import BaseModel, ConfigDict, Field, field_validator


class PedestrianCostConfig(BaseModel):
    """Coeficientes configurables; son supuestos de piloto, no mediciones locales."""

    model_config = ConfigDict(frozen=True, allow_inf_nan=False, extra="forbid")

    version: str = "pilot_assumptions_v1"
    walking_speed_mps: float = Field(default=1.25, gt=0, le=3)
    unlit_night_multiplier: float = Field(default=1.2, ge=1, le=5)
    unknown_surface_multiplier: float = Field(default=1.0, ge=1, le=5)
    surface_multipliers: dict[str, float] = Field(
        default_factory=lambda: {
            "gravel": 1.2,
            "compacted": 1.1,
            "fine_gravel": 1.2,
            "ground": 1.35,
            "dirt": 1.35,
            "earth": 1.35,
            "grass": 1.4,
            "mud": 1.7,
            "sand": 1.8,
            "cobblestone": 1.25,
        }
    )
    smoothness_multipliers: dict[str, float] = Field(
        default_factory=lambda: {
            "intermediate": 1.1,
            "bad": 1.35,
            "very_bad": 1.7,
            "horrible": 2.0,
            "very_horrible": 2.5,
        }
    )

    @field_validator("surface_multipliers", "smoothness_multipliers")
    @classmethod
    def validate_multipliers(cls, values: dict[str, float]) -> dict[str, float]:
        if any(not isfinite(value) or value < 1 or value > 5 for value in values.values()):
            raise ValueError("Los multiplicadores deben ser finitos y estar entre 1 y 5.")
        return values


def _tag(attrs: dict[str, Any], key: str) -> str | None:
    value = attrs.get(key)
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        value = value[0] if value else None
    return str(value).strip().lower() if value is not None else None


def _surface_factor(attrs: dict[str, Any], config: PedestrianCostConfig) -> float:
    surface = _tag(attrs, "surface")
    smoothness = _tag(attrs, "smoothness")
    factor = config.unknown_surface_multiplier
    if surface is not None:
        factor = config.surface_multipliers.get(surface, config.unknown_surface_multiplier)
    if smoothness is not None:
        factor = max(factor, config.smoothness_multipliers.get(smoothness, 1.0))
    return factor


def derive_edge_costs(
    attrs: dict[str, Any],
    *,
    config: PedestrianCostConfig = PedestrianCostConfig(),
) -> dict[str, float | bool | str]:
    """Calcula tiempos de referencia y banderas de cautela para una arista.

    `step_free` solo descarta escaleras conocidas; no certifica accesibilidad
    universal, pues faltan pendiente, ancho, vados y continuidad de banquetas.
    """
    length_m = float(attrs["length_m"])
    if not isfinite(length_m) or length_m <= 0:
        raise ValueError("Cada tramo peatonal requiere length_m positivo y finito.")
    base_time_s = length_m / config.walking_speed_mps
    surface_factor = _surface_factor(attrs, config)
    highway = _tag(attrs, "highway")
    stairs = _tag(attrs, "stairs")
    conveying = _tag(attrs, "conveying")
    has_steps = (
        highway == "steps"
        or stairs == "yes"
        or conveying in {"stairs", "escalator"}
    )
    lit = _tag(attrs, "lit")
    night_factor = config.unlit_night_multiplier if lit == "no" else 1.0
    result: dict[str, float | bool | str] = {
        "walk_time_s": round(base_time_s, 2),
        "walk_cost_general_s": round(base_time_s * surface_factor, 2),
        "walk_cost_night_s": round(base_time_s * surface_factor * night_factor, 2),
        "walk_surface_factor": round(surface_factor, 3),
        "walk_night_factor": round(night_factor, 3),
        "step_free": not has_steps,
        "walk_cost_model": config.version,
    }
    if not has_steps:
        result["walk_cost_step_free_s"] = round(base_time_s * surface_factor, 2)
    return result


def apply_pedestrian_costs(
    graph: nx.MultiDiGraph,
    *,
    config: PedestrianCostConfig = PedestrianCostConfig(),
) -> nx.MultiDiGraph:
    """Retorna una copia con impedancias derivadas y metadatos del modelo."""
    if not graph.is_directed() or not graph.number_of_edges():
        raise ValueError("Se requiere un grafo peatonal dirigido y no vacío.")
    result = graph.copy()
    for _, _, _, attrs in result.edges(keys=True, data=True):
        attrs.update(derive_edge_costs(attrs, config=config))
    result.graph["pedestrian_cost_model"] = config.version
    result.graph["assumed_walking_speed_mps"] = config.walking_speed_mps
    result.graph["night_unlit_multiplier"] = config.unlit_night_multiplier
    return result
