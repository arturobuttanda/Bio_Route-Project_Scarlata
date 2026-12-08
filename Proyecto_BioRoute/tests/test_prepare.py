from datetime import UTC, datetime

import pytest

from backend.routing.pilot import stop_coverage
from backend.routing.pipeline import synthetic_inputs
from backend.routing.prepare import PilotDraft, ReviewedPOI, ReviewedStop, prepare_config
from backend.sources.finalize_access_review import (
    FinalizedAccessReport,
    FinalizedAccessSummary,
    FinalizedAnchor,
)

_DUMMY_SHA = "a" * 64


def _finalized_report(
    poi: ReviewedPOI,
    stop: ReviewedStop,
    *,
    poi_eligible: bool = True,
) -> FinalizedAccessReport:
    reviewed_at = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    return FinalizedAccessReport(
        summary=FinalizedAccessSummary(
            candidate_count=2,
            verified_count=2,
            rejected_count=0,
            pending_count=0,
            eligible_for_pilot_count=2 if poi_eligible else 1,
            beyond_tolerance_count=0,
            outside_largest_component_count=0,
            max_snap_m=50.0,
            catalog_sha256=_DUMMY_SHA,
            candidates_sha256=_DUMMY_SHA,
            decisions_sha256=_DUMMY_SHA,
            walk_graph_sha256=_DUMMY_SHA,
        ),
        anchors=[
            FinalizedAnchor(
                record_id=poi.poi_id,
                role="poi",
                candidate_walk_node=100,
                access_longitude=poi.longitude,
                access_latitude=poi.latitude,
                walk_node=100,
                access_offset_m=3.0,
                weak_component_id=0,
                in_largest_component=True,
                eligible_for_pilot=poi_eligible,
                reviewer="auditor",
                evidence="Verificación fotográfica en puerta principal.",
                reviewed_at=reviewed_at,
                snap_within_tolerance=True,
            ),
            FinalizedAnchor(
                record_id=stop.stop_id,
                role="stop",
                candidate_walk_node=2,
                access_longitude=stop.longitude,
                access_latitude=stop.latitude,
                walk_node=2,
                access_offset_m=0.0,
                weak_component_id=0,
                in_largest_component=True,
                eligible_for_pilot=True,
                reviewer="auditor",
                evidence="Verificación de acceso a estación.",
                reviewed_at=reviewed_at,
                snap_within_tolerance=True,
            ),
        ],
    )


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
    report = _finalized_report(poi, stop)
    prepared = prepare_config(walk, draft, report, access_review_sha256=_DUMMY_SHA)
    assert prepared.access_review_sha256 == _DUMMY_SHA
    assert prepared.pois[0].walk_node == 100
    assert 0 < prepared.pois[0].access_offset_m < 5
    assert poi.poi_id in stop_coverage(walk, prepared)[stop.stop_id]
    walk[100][2]["length_m"] = 400
    assert poi.poi_id not in stop_coverage(walk, prepared)[stop.stop_id]

    rejected = draft.model_copy(
        update={"pois": (poi.model_copy(update={"access_verified": False}),), "max_snap_m": 1}
    )
    with pytest.raises(ValueError, match=r"(?s)pendiente de revisión.*anclaje"):
        prepare_config(walk, rejected, report, access_review_sha256=_DUMMY_SHA)

    ineligible_report = _finalized_report(poi, stop, poi_eligible=False)
    with pytest.raises(ValueError, match="falta revisión elegible del acceso"):
        prepare_config(walk, draft, ineligible_report, access_review_sha256=_DUMMY_SHA)
