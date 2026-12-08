from hashlib import sha256
from pathlib import Path

import geopandas as gpd
import networkx as nx
import pytest
from shapely.geometry import LineString, box

from backend.sources import pedestrian


def test_pedestrian_export_preserves_direction_and_metric_weights(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    graph = nx.MultiDiGraph()
    graph.add_node(1, x=-99.17, y=19.38)
    graph.add_node(2, x=-99.169, y=19.38)
    graph.add_edge(1, 2, key=0)
    graph.add_edge(
        1, 2, key=1, geometry=LineString([(-99.17, 19.38), (-99.1695, 19.381), (-99.169, 19.38)])
    )
    border = box(-99.18, 19.37, -99.16, 19.39)
    boundary = gpd.GeoDataFrame(geometry=[border, border], crs="EPSG:4326")
    boundary.attrs["boundary_source"] = "bbox"

    def download(polygon, *, network_type, retain_all):
        assert polygon.equals(border)
        assert network_type == "walk" and retain_all
        return graph

    monkeypatch.setattr(pedestrian, "get_benito_juarez_polygon", lambda **_: boundary)
    monkeypatch.setattr(pedestrian.ox, "graph_from_polygon", download)
    target = tmp_path / "walk.graphml"
    with pytest.raises(RuntimeError, match="polígono OSM"):
        pedestrian.build_pedestrian_network(target)

    summary = pedestrian.build_pedestrian_network(target, allow_bbox=True)
    restored = nx.read_graphml(target, node_type=int)
    assert summary.boundary_source == "bbox"
    assert summary.edges == 2 and summary.weak_components == 1
    assert restored.has_edge(1, 2, 0) and not restored.has_edge(2, 1)
    assert 100 < restored[1][2][0]["length_m"] < 110
    assert restored[1][2][1]["length_m"] > 200
    assert "length_m" not in graph[1][2][0]


def test_local_extract_exports_real_osm_xml_fixture(tmp_path: Path) -> None:
    source = tmp_path / "fixture.osm"
    source.write_text(
        '<osm version="0.6" generator="fixture">'
        '<node id="1" lat="19.380" lon="-99.170"/>'
        '<node id="2" lat="19.380" lon="-99.169"/>'
        '<way id="3"><nd ref="1"/><nd ref="2"/>'
        '<tag k="highway" v="footway"/></way></osm>',
        encoding="utf-8",
    )
    output = tmp_path / "pedestrian.graphml"
    summary = pedestrian.import_pedestrian_extract(source, output)
    assert summary.boundary_source == "local_extract"
    assert summary.buffer_m is None
    assert summary.extract_sha256 == sha256(source.read_bytes()).hexdigest()
    assert summary.nodes == summary.edges == 2
    restored = nx.read_graphml(output, node_type=int)
    assert restored.has_edge(1, 2) and restored.has_edge(2, 1)
    assert 100 < restored[1][2]["length_m"] < 110
