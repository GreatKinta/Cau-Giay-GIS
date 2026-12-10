"""Automated Integration Tests for the FastAPI GIS Backend & Live Dijkstra Routing."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.api import app

client = TestClient(app)


def test_api_health():
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["wards"] == 3
    assert body["grid_cells"] > 1000
    assert body["pois"] > 500


def test_api_geojson_layers():
    for endpoint, min_features in [
        ("/api/layers/district", 1),
        ("/api/layers/wards", 3),
        ("/api/layers/pois", 500),
        ("/api/layers/grid", 1000),
        ("/api/layers/analysis/buffers", 6),
        ("/api/layers/analysis/isochrones", 6),
        ("/api/layers/analysis/voronoi", 100),
        ("/api/layers/analysis/underserved", 0),
    ]:
        res = client.get(endpoint)
        assert res.status_code == 200, f"Endpoint {endpoint} failed with {res.status_code}"
        fc = res.json()
        assert fc["type"] == "FeatureCollection"
        assert len(fc["features"]) >= min_features


def test_api_summary_payload():
    res = client.get("/api/stats/summary")
    assert res.status_code == 200
    data = res.json()
    assert len(data["wards"]) == 3
    assert len(data["buffer_vs_network"]) == 6
    assert len(data["landmarks"]) >= 5
    assert set(data["scenarios"].keys()) == {"balanced", "young_family", "elderly", "student"}


def test_api_live_point_query_at_electric_power_university():
    # Electric Power University (235 Hoang Quoc Viet, Cau Giay)
    res = client.get("/api/query/point", params={"lat": 21.0464, "lon": 105.7850})
    assert res.status_code == 200
    data = res.json()
    assert data["in_district"] is True
    assert data["ward_name"] == "Nghĩa Đô"
    assert data["scores"]["cai_balanced"] > 80.0
    assert set(data["nearest"].keys()) == {"school", "hospital", "bus"}
    routes = data["routes_geojson"]["features"]
    assert len(routes) == 3
    for feat in routes:
        assert feat["geometry"]["type"] == "LineString"
        assert len(feat["geometry"]["coordinates"]) >= 2


def test_api_serves_react_production_spa():
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers.get("content-type", "")
    assert "Cầu Giấy GIS Maps" in res.text
