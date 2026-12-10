"""Automated Spatial Quality & Mathematical Integrity Tests for the Cau Giay GIS Pipeline."""

from __future__ import annotations

import sqlite3

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest

from src.config import CRS_METRIC, FACILITY_SPECS, GPKG_PATH, MAPS_DIR, TABLES_DIR, WEIGHT_SCENARIOS


def test_geopackage_exists_and_has_3nf_tables():
    assert GPKG_PATH.exists(), f"GeoPackage not found at {GPKG_PATH}"
    with sqlite3.connect(GPKG_PATH) as conn:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}

    expected_layers = {
        "district",
        "wards",
        "facility_types",
        "poi_facilities",
        "road_walk_nodes",
        "road_walk_edges",
        "road_drive_nodes",
        "road_drive_edges",
        "accessibility_grid",
        "service_buffers",
        "service_isochrones",
        "voronoi_zones",
        "ward_summary",
    }
    missing = expected_layers - tables
    assert not missing, f"Missing expected tables/layers in GeoPackage: {missing}"


def test_crs_integrity_all_metric_layers():
    metric_layers = [
        "district",
        "wards",
        "poi_facilities",
        "accessibility_grid",
        "service_buffers",
        "service_isochrones",
        "voronoi_zones",
        "ward_summary",
    ]
    for layer in metric_layers:
        gdf = gpd.read_file(GPKG_PATH, layer=layer)
        assert gdf.crs is not None, f"Layer '{layer}' has no CRS"
        assert gdf.crs.to_string() == CRS_METRIC, f"Layer '{layer}' CRS is {gdf.crs}, expected {CRS_METRIC}"
        assert gdf.geometry.notna().all(), f"Layer '{layer}' contains null geometries"
        assert gdf.geometry.is_valid.all(), f"Layer '{layer}' contains invalid geometries"


def test_district_and_wards_geometry_area():
    district = gpd.read_file(GPKG_PATH, layer="district")
    wards = gpd.read_file(GPKG_PATH, layer="wards")
    dist_area = float(district.geometry.area.sum()) / 1e6
    wards_area = float(wards.geometry.area.sum()) / 1e6

    assert len(wards) == 3, f"Expected 3 post-2025 Cau Giay wards, got {len(wards)}"
    assert 11.5 <= dist_area <= 14.0, f"District area {dist_area:.2f} km² outside expected ~12.46 km²"
    assert abs(dist_area - wards_area) / dist_area < 0.03, "District and sum of wards areas diverge > 3%"


def test_pois_present_for_all_three_categories_and_edge_buffer():
    pois = gpd.read_file(GPKG_PATH, layer="poi_facilities")
    for cat in ("school", "hospital", "bus"):
        sub = pois[pois["type_code"] == cat]
        in_cg = sub[sub["in_cau_giay"]]
        in_buf = sub[~sub["in_cau_giay"]]
        assert len(in_cg) >= 5, f"Too few '{cat}' POIs inside Cau Giay: {len(in_cg)}"
        assert len(in_buf) >= 5, f"Edge buffer (+2km) missing POIs for '{cat}': {len(in_buf)}"


def test_network_vs_euclidean_triangle_inequality():
    grid = gpd.read_file(GPKG_PATH, layer="accessibility_grid")
    assert len(grid) > 800, f"Expected >800 grid cells at 100m resolution, got {len(grid)}"

    for cat in ("school", "hospital", "bus"):
        euc = grid[f"dist_{cat}_euc_m"].values
        net = grid[f"dist_{cat}_net_m"].values
        assert not np.isnan(euc).any(), f"NaN in Euclidean distance for {cat}"
        assert not np.isnan(net).any(), f"NaN in Network distance for {cat}"
        # Network travel distance must be >= Euclidean straight-line distance
        assert (net >= euc - 0.5).all(), f"Triangle inequality violated for {cat}: min(net - euc) = {(net - euc).min():.2f}m"


def test_buffer_always_ge_network_isochrone_coverage():
    buffers = gpd.read_file(GPKG_PATH, layer="service_buffers")
    isochrones = gpd.read_file(GPKG_PATH, layer="service_isochrones")

    for cat in ("school", "hospital", "bus"):
        for t_m in (FACILITY_SPECS[cat]["threshold_good_m"], FACILITY_SPECS[cat]["threshold_std_m"]):
            b_area = float(buffers[(buffers["type_code"] == cat) & (buffers["threshold_m"] == t_m)]["area_km2"].iloc[0])
            i_area = float(isochrones[(isochrones["type_code"] == cat) & (isochrones["threshold_m"] == t_m)]["area_km2"].iloc[0])
            assert b_area >= i_area - 1e-4, f"Isochrone ({i_area}) exceeded Buffer ({b_area}) for {cat} @ {t_m}m"


def test_cai_scores_bounded_and_weights_sum_to_one():
    grid = gpd.read_file(GPKG_PATH, layer="accessibility_grid")
    for sc_key, sc_info in WEIGHT_SCENARIOS.items():
        w = sc_info["weights"]
        assert abs(sum(w.values()) - 1.0) < 1e-6, f"Scenario '{sc_key}' weights do not sum to 1"
        col = f"cai_{sc_key}"
        assert col in grid.columns
        vals = grid[col].values
        assert not np.isnan(vals).any()
        assert (vals >= 0.0).all() and (vals <= 100.0).all(), f"CAI out of [0, 100] in '{col}'"


def test_outputs_maps_and_tables_generated():
    expected_maps = [
        "01_hien_trang_tien_ich_cau_giay.png",
        "02_so_sanh_buffer_vs_network.png",
        "03_da_giac_voronoi_thiessen.png",
        "04_diem_tiep_can_thanh_phan.png",
        "05_chi_so_tong_hop_CAI_va_vung_lom.png",
        "06_bieu_do_so_sanh_8_phuong.png",
    ]
    for fname in expected_maps:
        p = MAPS_DIR / fname
        assert p.exists() and p.stat().st_size > 50_000, f"Missing or empty map: {p}"

    assert (TABLES_DIR / "ward_accessibility_summary.csv").exists()
    assert (TABLES_DIR / "buffer_vs_network_comparison.csv").exists()
