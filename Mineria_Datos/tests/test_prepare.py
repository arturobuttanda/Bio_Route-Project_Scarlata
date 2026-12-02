import pytest

from src.simulation.pilot import stop_coverage
from src.simulation.pipeline import synthetic_inputs
from src.simulation.prepare import PilotDraft, ReviewedPOI, ReviewedStop, prepare_config


def test_prepare_validates_and_counts_access_offsets() -> None:
    _, walk, config = synthetic_inputs()
    poi = ReviewedPOI(
        **config.pois[0].model_dump(exclude={"walk_node", "access_offset_m"}),
        longitude=walk.nodes[100]["x"] + 0.00003,
        latitude=walk.nodes[100]["y"],
        access_verified=True,
    )
    stop = ReviewedStop(
        stop_id="terminal",
        arrival=(1, 2, 0),
        longitude=walk.nodes[2]["x"],
        latitude=walk.nodes[2]["y"],
        access_verified=True,
    )
    draft = PilotDraft(**config.model_dump(exclude={"pois", "stops"}), pois=(poi,), stops=(stop,))
    prepared = prepare_config(walk, draft)
    assert prepared.pois[0].walk_node == 100
    assert 0 < prepared.pois[0].access_offset_m < 5
    assert poi.poi_id in stop_coverage(walk, prepared)[stop.stop_id]
    walk[100][2]["length_m"] = 400
    assert poi.poi_id not in stop_coverage(walk, prepared)[stop.stop_id]
    rejected = draft.model_copy(
        update={"pois": (poi.model_copy(update={"access_verified": False}),), "max_snap_m": 1}
    )
    with pytest.raises(ValueError, match=r"(?s)pendiente de revisión.*anclaje"):
        prepare_config(walk, rejected)
