import networkx as nx
import pytest

from backend.models.schemas import Corridor, EdgeRestriction, Scenario
from backend.routing.engine import evaluate_scenario


@pytest.mark.parametrize(
    ("alternate_time", "expected_status"), [(3600, "feasible"), (3601, "over_limit")]
)
def test_closure_uses_fixed_nominal_limit(alternate_time: int, expected_status: str) -> None:
    graph = nx.MultiDiGraph()
    graph.add_edge(1, 2, key=0, travel_time_s=2400)
    graph.add_edge(1, 2, key=1, travel_time_s=alternate_time)
    corridor = Corridor(corridor_id="A", origin_node=1, destination_node=2)
    scenario = Scenario(
        scenario_id="closure",
        restrictions=(EdgeRestriction(edge=(1, 2, 0), reason="cierre", closed=True),),
    )

    (result,) = evaluate_scenario(graph, (corridor,), scenario)

    assert result.status == expected_status
    assert result.reference_time_s == 2400
    assert result.max_time_s == 3600
    assert result.scenario_time_s == alternate_time
    assert result.edges == ((1, 2, 1),)
    assert graph.has_edge(1, 2, 0)
