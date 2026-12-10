"""Step 2: Preprocess spatial layers, reproject to UTM 48N (EPSG:32648), deduplicate POIs,
and construct a 3NF Relational Spatial Database in OGC GeoPackage format (cau_giay_gis.gpkg).
"""

from __future__ import annotations

import logging
from typing import List

import geopandas as gpd
import numpy as np
import osmnx as ox
import pandas as pd
from scipy.spatial import cKDTree
from shapely.ops import unary_union

from src.config import (
    CRS_METRIC,
    CRS_WGS84,
    FACILITY_SPECS,
    GPKG_PATH,
    POI_DEDUP_RADIUS_M,
    RAW_DIR,
    ensure_directories,
)

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def deduplicate_pois(gdf_m: gpd.GeoDataFrame, radius_m: float = POI_DEDUP_RADIUS_M) -> gpd.GeoDataFrame:
    """Cluster nearby duplicate OSM tags (e.g., node + building polygon for same school/hospital)
    within `radius_m`, preferring records with non-empty Vietnamese names.
    """
    if gdf_m.empty:
        return gdf_m

    # Sort so named entries come first and are preserved as cluster representatives
    gdf = gdf_m.copy()
    gdf["_has_name"] = (gdf["name"].fillna("").str.strip() != "").astype(int)
    gdf["_name_len"] = gdf["name"].fillna("").str.len()
    gdf = gdf.sort_values(["_has_name", "_name_len"], ascending=[False, False]).reset_index(drop=True)

    coords = np.column_stack([gdf.geometry.x.values, gdf.geometry.y.values])
    tree = cKDTree(coords)

    kept_indices: List[int] = []
    visited = np.zeros(len(gdf), dtype=bool)

    for i in range(len(gdf)):
        if visited[i]:
            continue
        kept_indices.append(i)
        neighbors = tree.query_ball_point(coords[i], r=radius_m)
        for nb in neighbors:
            visited[nb] = True

    result = gdf.iloc[kept_indices].drop(columns=["_has_name", "_name_len"]).reset_index(drop=True)
    return result


def prepare_wards_and_district() -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """Load, validate, and project district & wards to EPSG:32648."""
    district = gpd.read_file(RAW_DIR / "cau_giay_district.geojson").to_crs(CRS_METRIC)
    wards = gpd.read_file(RAW_DIR / "cau_giay_wards.geojson").to_crs(CRS_METRIC)

    district["geometry"] = district.geometry.make_valid()
    district["area_km2"] = (district.geometry.area / 1e6).round(4)

    wards["geometry"] = wards.geometry.make_valid()
    wards["area_km2"] = (wards.geometry.area / 1e6).round(4)
    wards["pop_density_per_km2"] = (wards["population_est"] / wards["area_km2"]).round(1)

    logger.info(
        "District area: %.3f km² | %d wards (total area: %.3f km²)",
        district["area_km2"].iloc[0],
        len(wards),
        wards["area_km2"].sum(),
    )
    return district, wards


def prepare_facility_types_table() -> pd.DataFrame:
    """Create 3NF lookup table `facility_types`."""
    rows = []
    for code, spec in FACILITY_SPECS.items():
        rows.append(
            {
                "type_code": spec["type_code"],
                "type_name": spec["type_name"],
                "travel_mode": spec["travel_mode"],
                "speed_m_per_min": spec["speed_m_per_min"],
                "threshold_good_m": spec["threshold_good_m"],
                "threshold_std_m": spec["threshold_std_m"],
                "threshold_max_m": spec["threshold_max_m"],
                "sigma_m": spec["sigma_m"],
                "default_weight": spec["default_weight"],
                "color": spec["color"],
            }
        )
    return pd.DataFrame(rows)


def prepare_pois(district_m: gpd.GeoDataFrame, wards_m: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Convert all 3 POI layers to centroids in EPSG:32648, deduplicate, and spatial-join wards."""
    district_geom = unary_union(district_m.geometry)
    all_pois: List[gpd.GeoDataFrame] = []

    for cat in ("school", "hospital", "bus"):
        path = RAW_DIR / f"poi_{cat}.geojson"
        gdf = gpd.read_file(path)
        if gdf.empty:
            logger.warning("Category '%s' has 0 raw features!", cat)
            continue

        gdf_m = gdf.to_crs(CRS_METRIC)
        # Convert polygon/line features (school campuses, hospitals) to representative point inside polygon
        gdf_m["geometry"] = gdf_m.geometry.apply(
            lambda geom: geom if geom.geom_type == "Point" else geom.representative_point()
        )

        # Filter out clearly irrelevant school/healthcare tags if any
        before = len(gdf_m)
        dedup_r = 45.0 if cat in ("school", "hospital") else 25.0
        gdf_m = deduplicate_pois(gdf_m, radius_m=dedup_r)
        after = len(gdf_m)

        # Assign readable fallback names where OSM lacks a name
        default_label = {
            "school": "Trường học (chưa rõ tên OSM)",
            "hospital": "Cơ sở y tế (chưa rõ tên OSM)",
            "bus": "Điểm dừng xe buýt",
        }[cat]
        gdf_m["name"] = gdf_m["name"].fillna("").str.strip()
        missing_mask = gdf_m["name"] == ""
        gdf_m.loc[missing_mask, "name"] = [
            f"{default_label} #{i + 1}" for i in range(int(missing_mask.sum()))
        ]

        gdf_m["poi_id"] = [f"{cat[:3].upper()}_{i + 1:04d}" for i in range(len(gdf_m))]
        gdf_m["in_cau_giay"] = gdf_m.geometry.within(district_geom)

        logger.info(
            "Category '%s': %d raw -> %d deduplicated (%d inside Cau Giay, %d in +2km edge buffer)",
            cat,
            before,
            after,
            int(gdf_m["in_cau_giay"].sum()),
            int((~gdf_m["in_cau_giay"]).sum()),
        )
        all_pois.append(gdf_m)

    pois_all = gpd.GeoDataFrame(pd.concat(all_pois, ignore_index=True), crs=CRS_METRIC)

    # Spatial join with wards to populate FK ward_id (only for inside Cau Giay)
    joined = gpd.sjoin(
        pois_all,
        wards_m[["ward_id", "ward_name", "geometry"]],
        how="left",
        predicate="within",
    )
    # Drop duplicates if a point falls right on a shared ward boundary
    joined = joined.drop_duplicates(subset=["poi_id"]).drop(columns=["index_right"])
    joined["ward_id"] = joined["ward_id"].fillna("BUFFER_OUTSIDE")
    joined["ward_name"] = joined["ward_name"].fillna("Vùng đệm (+2km)")

    # Store WGS84 lon/lat attributes for fast WebGIS popup display
    wgs_pts = joined.to_crs(CRS_WGS84).geometry
    joined["lon"] = wgs_pts.x.round(6)
    joined["lat"] = wgs_pts.y.round(6)

    cols = [
        "poi_id",
        "osm_id",
        "name",
        "type_code",
        "sub_category",
        "operator",
        "address",
        "ward_id",
        "ward_name",
        "in_cau_giay",
        "lon",
        "lat",
        "geometry",
    ]
    return joined[cols].reset_index(drop=True)


def prepare_road_layers(district_m: gpd.GeoDataFrame) -> dict[str, gpd.GeoDataFrame]:
    """Load GraphML road networks, project to EPSG:32648, and export clean nodes/edges tables."""
    layers: dict[str, gpd.GeoDataFrame] = {}
    for net_type in ("walk", "drive"):
        G = ox.load_graphml(RAW_DIR / f"roads_{net_type}.graphml")
        G_proj = ox.project_graph(G, to_crs=CRS_METRIC)
        nodes, edges = ox.graph_to_gdfs(G_proj, nodes=True, edges=True)

        nodes = nodes.reset_index()[["osmid", "x", "y", "geometry"]].copy()
        nodes["osmid"] = nodes["osmid"].astype(str)

        edges = edges.reset_index()
        keep_cols = [c for c in ["u", "v", "key", "name", "highway", "length", "oneway", "geometry"] if c in edges.columns]
        edges = edges[keep_cols].copy()
        for col in ["u", "v", "name", "highway"]:
            if col in edges.columns:
                edges[col] = edges[col].astype(str)

        layers[f"road_{net_type}_nodes"] = nodes
        layers[f"road_{net_type}_edges"] = edges
        logger.info("Road network '%s': %d nodes, %d edges (EPSG:32648)", net_type, len(nodes), len(edges))

    return layers


def write_geopackage(
    district_m: gpd.GeoDataFrame,
    wards_m: gpd.GeoDataFrame,
    facility_types_df: pd.DataFrame,
    pois_m: gpd.GeoDataFrame,
    road_layers: dict[str, gpd.GeoDataFrame],
) -> None:
    """Persist all normalized spatial & attribute tables into cau_giay_gis.gpkg."""
    if GPKG_PATH.exists():
        GPKG_PATH.unlink()

    district_m.to_file(GPKG_PATH, layer="district", driver="GPKG")
    wards_m.to_file(GPKG_PATH, layer="wards", driver="GPKG")
    pois_m.to_file(GPKG_PATH, layer="poi_facilities", driver="GPKG")

    for layer_name, gdf in road_layers.items():
        gdf.to_file(GPKG_PATH, layer=layer_name, driver="GPKG")

    # Save non-spatial lookup table `facility_types` inside the same SQLite GeoPackage
    import sqlite3

    with sqlite3.connect(GPKG_PATH) as conn:
        facility_types_df.to_sql("facility_types", conn, if_exists="replace", index=False)

    logger.info("GeoPackage 3NF database written successfully to %s", GPKG_PATH)


def main() -> None:
    ensure_directories()
    district_m, wards_m = prepare_wards_and_district()
    facility_types_df = prepare_facility_types_table()
    pois_m = prepare_pois(district_m, wards_m)
    road_layers = prepare_road_layers(district_m)
    write_geopackage(district_m, wards_m, facility_types_df, pois_m, road_layers)
    logger.info("Step 2 (Preprocessing & GeoPackage 3NF) completed successfully.")


if __name__ == "__main__":
    main()
