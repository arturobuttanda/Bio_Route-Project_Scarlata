"""Candidatos factibles y optimización de planes del piloto."""

from collections import Counter
from itertools import islice, product
from math import isfinite, prod
from random import Random
from typing import Literal

import networkx as nx
from deap import base, tools
from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.models.schemas import Corridor, CorridorResult, EdgeRef, Scenario
from backend.routing.engine import evaluate_scenario, scenario_graph

Method = Literal["dijkstra", "nsga2", "spea2", "exact"]


class POI(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)
    poi_id: str
    name: str
    kind: Literal["hospital", "escuela", "metro", "metrobus"]
    zone: str
    source: str
    weight: float = Field(gt=0)
    walk_node: int
    access_offset_m: float = Field(default=0.0, ge=0, allow_inf_nan=False)


class Stop(BaseModel):
    model_config = ConfigDict(frozen=True)
    stop_id: str
    arrival: EdgeRef
    walk_node: int
    access_offset_m: float = Field(default=0.0, ge=0, allow_inf_nan=False)


class PilotOptions(BaseModel):
    model_config = ConfigDict(frozen=True)
    corridors: tuple[Corridor, ...] = Field(min_length=2, max_length=3)
    scenarios: tuple[Scenario, ...] = Field(min_length=1)
    permanent_exclusions: Scenario = Scenario(scenario_id="legal")
    time_band: str
    demand_basis: Literal["estimated", "synthetic", "exploratory"] = "estimated"
    access_review_sha256: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$"
    )
    access_profile: Literal[
        "distance", "general_time", "night_time", "step_free_time"
    ] = "distance"
    walk_access_equivalent_m: float = Field(default=400.0, gt=0, le=400)
    seeds: tuple[int, ...] = (42, 43, 44)
    candidates_per_corridor: int = Field(default=8, ge=1, le=20)
    prioritize_access_routes: bool = False
    generations: int = Field(default=12, ge=1)
    population: int = Field(default=24, ge=4)
    spea2: bool = True


class PilotConfig(PilotOptions):
    pois: tuple[POI, ...] = Field(min_length=1)
    stops: tuple[Stop, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_ids(self) -> "PilotConfig":
        groups = (
            [x.corridor_id for x in self.corridors],
            [x.poi_id for x in self.pois],
            [x.stop_id for x in self.stops],
            [x.scenario_id for x in self.scenarios],
            list(self.seeds),
        )
        if any(len(set(group)) != len(group) for group in groups) or not self.seeds:
            raise ValueError("Se requieren identificadores únicos y al menos una semilla.")
        if any(c.origin_node == c.destination_node for c in self.corridors):
            raise ValueError("Cada corredor requiere terminales distintas.")
        if any(
            s.time_multiplier != 1 or not s.closed for s in self.permanent_exclusions.restrictions
        ):
            raise ValueError("Las exclusiones permanentes deben ser cierres.")
        return self


class Candidate(BaseModel):
    model_config = ConfigDict(frozen=True)
    edges: tuple[EdgeRef, ...]
    seconds: float
    length_m: float
    stops: tuple[str, ...]
    covered: tuple[str, ...]
    evidence: tuple[tuple[str, str], ...]


class Plan(BaseModel):
    model_config = ConfigDict(frozen=True)
    plan_id: str
    method: Method
    seed: int | None
    scenario_id: str
    paths: tuple[Candidate | None, ...]
    coverage: float
    weighted_covered: float
    total_weight: float
    mean_time_s: float | None
    overlap_m: float
    evaluations: int = 1


def stop_coverage(walk: nx.Graph, config: PilotConfig) -> dict[str, tuple[str, ...]]:
    """Evalúa el alcance peatonal por distancia o perfil de tiempo generalizado."""
    missing = {p.walk_node for p in config.pois} | {s.walk_node for s in config.stops}
    if missing.difference(walk.nodes):
        raise ValueError("Hay puntos o paradas sin anclaje a la red peatonal.")
    if config.access_profile == "distance":
        weight = "length_m"
        speed_mps = 1.25
        cutoff = config.walk_access_equivalent_m
        access_graph = walk
    else:
        weight_by_profile = {
            "general_time": "walk_cost_general_s",
            "night_time": "walk_cost_night_s",
            "step_free_time": "walk_cost_step_free_s",
        }
        weight = weight_by_profile[config.access_profile]
        speed_mps = float(walk.graph.get("assumed_walking_speed_mps", 1.25))
        if not isfinite(speed_mps) or speed_mps <= 0:
            raise ValueError("La velocidad base de la red peatonal debe ser positiva.")
        cutoff = config.walk_access_equivalent_m / speed_mps
        if config.access_profile == "step_free_time":
            if walk.is_multigraph():
                allowed_edges = [
                    (u, v, key)
                    for u, v, key, attrs in walk.edges(keys=True, data=True)
                    if attrs.get("step_free") is True
                ]
            else:
                allowed_edges = [
                    (u, v)
                    for u, v, attrs in walk.edges(data=True)
                    if attrs.get("step_free") is True
                ]
            access_graph = walk.edge_subgraph(allowed_edges)
        else:
            access_graph = walk
    for _, _, attrs in access_graph.edges(data=True):
        value = attrs.get(weight)
        if not isinstance(value, (float, int)) or not isfinite(value) or value <= 0:
            raise ValueError(f"La red peatonal requiere costos positivos y finitos: {weight}.")
    reverse = access_graph.reverse(copy=False) if access_graph.is_directed() else access_graph
    result = {}
    for stop in config.stops:
        distances = (
            nx.single_source_dijkstra_path_length(
                reverse, stop.walk_node, cutoff=cutoff, weight=weight
            )
            if stop.walk_node in reverse
            else {}
        )
        result[stop.stop_id] = tuple(
            p.poi_id
            for p in config.pois
            if distances.get(p.walk_node, float("inf"))
            + (p.access_offset_m + stop.access_offset_m)
            / (1.0 if config.access_profile == "distance" else speed_mps)
            <= cutoff
        )
    return result


def _alternatives(
    graph: nx.MultiDiGraph, baseline: CorridorResult, limit: int,
    access_by_edge: dict[EdgeRef, set[str]] | None = None,
) -> list[tuple[EdgeRef, ...]]:
    if baseline.status != "feasible":
        return []
    expanded = nx.DiGraph()
    for u, v, key, attrs in graph.edges(keys=True, data=True):
        edge = (u, v, key)
        expanded.add_edge(u, edge, seconds=float(attrs["travel_time_s"]))
        expanded.add_edge(edge, v, seconds=0.0)
    first = baseline.edges
    if access_by_edge:
        origin, destination = first[0][0], first[-1][1]
        budget = baseline.max_time_s
        assert budget is not None
        forward, prefixes = nx.single_source_dijkstra(expanded, origin, cutoff=budget, weight="seconds")
        backward, suffixes = nx.single_source_dijkstra(
            expanded.reverse(copy=False), destination, cutoff=budget, weight="seconds"
        )
        ranked: list[tuple[int, float, tuple[EdgeRef, ...]]] = []
        seen = {first}
        for edge in access_by_edge:
            if edge not in forward or edge not in backward:
                continue
            seconds = forward[edge] + backward[edge]
            if seconds > budget:
                continue
            path = prefixes[edge] + suffixes[edge][-2::-1]
            if len(path) != len(set(path)):
                continue
            route = tuple(path[1::2])
            if route in seen:
                continue
            seen.add(route)
            covered = set().union(*(access_by_edge.get(e, set()) for e in route))
            ranked.append((-len(covered), seconds, route))
        ranked.sort(key=lambda row: (row[0], row[1], repr(row[2])))
        return [first, *(row[2] for row in ranked[:limit - 1])]
    paths = nx.shortest_simple_paths(expanded, first[0][0], first[-1][1], weight="seconds")
    alternatives = [first]
    for path in islice(paths, limit):
        edges = tuple(path[1::2])
        seconds = sum(float(graph.edges[edge]["travel_time_s"]) for edge in edges)
        if seconds > baseline.max_time_s:
            break
        if edges != first and len(alternatives) < limit:
            alternatives.append(edges)
    return alternatives


def _pareto_search(
    sizes: tuple[int, ...], score, method: Method, seed: int, population: int, generations: int
) -> tuple[list[tuple[int, ...]], int]:
    """Selección DEAP con variación discreta y RNG local."""
    rng = Random(seed)
    select = tools.selNSGA2 if method == "nsga2" else tools.selSPEA2

    class Fitness(base.Fitness):
        weights = (1.0, -1.0, -1.0)

    class Individual(tuple):
        def __new__(cls, genes):
            individual = super().__new__(cls, genes)
            individual.fitness = Fitness(score(tuple(individual)))
            return individual

    def random_genes() -> tuple[int, ...]:
        return tuple(rng.randrange(size) for size in sizes)

    parents = [Individual((0,) * len(sizes))]
    parents.extend(Individual(random_genes()) for _ in range(population - 1))
    archive = tools.ParetoFront()
    archive.update(parents)
    for _ in range(generations):
        children = []
        for _ in range(population):
            left, right = rng.sample(parents, 2)
            genes = [rng.choice((a, b)) for a, b in zip(left, right, strict=True)]
            index = rng.randrange(len(sizes))
            genes[index] = rng.randrange(sizes[index])
            children.append(Individual(genes))
        archive.update(children)
        parents = select(parents + children, population)
    return sorted(set(map(tuple, archive))), population * (generations + 1)


def run_plans(
    road: nx.MultiDiGraph, walk: nx.Graph, config: PilotConfig
) -> tuple[list[Plan], list[CorridorResult]]:
    legal = scenario_graph(road, config.permanent_exclusions)
    access = stop_coverage(walk, config)
    access_by_edge: dict[EdgeRef, set[str]] = {}
    if config.prioritize_access_routes:
        for stop in config.stops:
            if access[stop.stop_id]:
                access_by_edge.setdefault(stop.arrival, set()).update(access[stop.stop_id])
    if any(not legal.has_edge(*stop.arrival) for stop in config.stops):
        raise ValueError("Una parada candidata no está en una arista legal.")
    weights = {p.poi_id: p.weight for p in config.pois}
    total = sum(weights.values())
    plans, baselines = [], []
    for scenario in config.scenarios:
        graph = scenario_graph(legal, scenario)
        reference = evaluate_scenario(legal, config.corridors, scenario)
        baselines.extend(reference)
        choices = []
        for baseline in reference:
            candidates = []
            for edges in _alternatives(graph, baseline, config.candidates_per_corridor, access_by_edge):
                stops = tuple(s.stop_id for s in config.stops if s.arrival in edges)
                candidates.append(
                    Candidate(
                        edges=edges,
                        seconds=sum(float(graph.edges[e]["travel_time_s"]) for e in edges),
                        length_m=sum(float(graph.edges[e]["length_m"]) for e in edges),
                        stops=stops,
                        covered=tuple(sorted({p for s in stops for p in access[s]})),
                        evidence=tuple((s, p) for s in stops for p in access[s]),
                    )
                )
            choices.append(candidates or [None])

        def make_plan(genes: tuple[int, ...], method: Method, seed: int | None, count: int) -> Plan:
            paths = tuple(group[i] for group, i in zip(choices, genes, strict=True))
            feasible = [p for p in paths if p is not None]
            timed = [
                (p.seconds, c.demand_weight)
                for c, p in zip(config.corridors, paths, strict=True)
                if p is not None
            ]
            covered = {poi for path in feasible for poi in path.covered}
            edge_counts = Counter(e for path in feasible for e in set(path.edges))
            overlap = sum(
                float(graph.edges[e]["length_m"]) for e, n in edge_counts.items() if n > 1
            )
            weight = sum(weights[p] for p in sorted(covered))
            suffix = "-".join(map(str, genes))
            return Plan(
                plan_id=f"{scenario.scenario_id}:{method}:{seed}:{suffix}",
                method=method,
                seed=seed,
                scenario_id=scenario.scenario_id,
                paths=paths,
                coverage=weight / total,
                weighted_covered=weight,
                total_weight=total,
                mean_time_s=(
                    sum(seconds * weight for seconds, weight in timed)
                    / sum(weight for _, weight in timed)
                    if timed
                    else None
                ),
                overlap_m=overlap,
                evaluations=count,
            )

        def score(genes: tuple[int, ...]) -> tuple[float, float, float]:
            plan = make_plan(genes, "nsga2", None, 1)
            return plan.coverage, plan.mean_time_s or 0.0, plan.overlap_m

        sizes = tuple(len(group) for group in choices)
        plans.append(make_plan((0,) * len(sizes), "dijkstra", None, 1))
        if all(group[0] is not None for group in choices):
            for method in ("nsga2", "spea2") if config.spea2 else ("nsga2",):
                for seed in config.seeds:
                    front, count = _pareto_search(
                        sizes, score, method, seed, config.population, config.generations
                    )
                    plans.extend(make_plan(genes, method, seed, count) for genes in front)
            if prod(sizes) <= 512:
                genes = min(
                    product(*(range(size) for size in sizes)),
                    key=lambda genes: (-score(genes)[0], *score(genes)[1:], genes),
                )
                plans.append(make_plan(genes, "exact", None, prod(sizes)))
    return plans, baselines
