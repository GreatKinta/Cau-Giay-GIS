"""Step 3: Spatial Accessibility Analysis Engine (Chapters 3, 4, 5, 6).

Performs:
  1. Regular 100m x 100m Grid generation over Cau Giay District (Raster/Grid model).
  2. Baseline Euclidean distance & Buffer coverage (300m / 500m / 1000m / 2000m).
  3. Voronoi / Thiessen service polygons (Chapter 3B) clipped cleanly to district.
  4. Road Network Analysis (Multi-source Dijkstra on 'walk' and reversed 'drive' graphs)
     with exact snap distances so network distance >= Euclidean distance.
  5. Road-hugging Network Isochrone polygons (Service Areas) for comparison vs Buffer.
  6. Distance-decay scoring [0, 100] and Weighted Overlay Composite Accessibility Index (CAI)
     across 4 demographic scenarios (Balanced, Young Family, Elderly, Student).
  7. Underserved zone ("vùng lõm tiếp cận") detection & 8-ward summary statistics.
"""

from __future__ import annotations

import logging
from typing import Dict, List, Tuple

import geopandas as gpd
import networkx as nx
import numpy as np
import osmnx as ox
import pandas as pd
from scipy.spatial import Voronoi, cKDTree
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from src.config import (
    CRS_METRIC,
    CRS_WGS84,
    FACILITY_SPECS,
    GPKG_PATH,
    GRID_SIZE_M,
    RAW_DIR,
    TABLES_DIR,
    UNDERSERVED_CAI_THRESHOLD,
    WEIGHT_SCENARIOS,
    ensure_directories,
)

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def build_regular_grid(wards_m: gpd.GeoDataFrame, cell_size: int = GRID_SIZE_M) -> gpd.GeoDataFrame:
    """Create a 100m x 100m regular grid clipped to Cau Giay wards."""
    minx, miny, maxx, maxy = wards_m.total_bounds
    xs = np.arange(np.floor(minx), np.ceil(maxx), cell_size)
    ys = np.arange(np.floor(miny), np.ceil(maxy), cell_size)

    cells = [box(x, y, x + cell_size, y + cell_size) for x in xs for y in ys]
    grid_raw = gpd.GeoDataFrame({"geometry": cells}, crs=CRS_METRIC)

    # Clip grid cells to exact ward boundaries so every cell knows its ward
    district_union = unary_union(wards_m.geometry)
    grid_raw = grid_raw[grid_raw.intersects(district_union)].copy()

    # Intersect with wards to keep ward assignment accurate, keep pieces >= 500 m²
    grid_wards = gpd.overlay(
        grid_raw,
        wards_m[["ward_id", "ward_name", "geometry"]],
        how="intersection",
    )
    grid_wards["cell_area_m2"] = grid_wards.geometry.area
    grid_wards = grid_wards[grid_wards["cell_area_m2"] >= 500.0].copy()
    grid_wards = grid_wards.reset_index(drop=True)
    grid_wards["cell_id"] = np.arange(1, len(grid_wards) + 1)

    centroids = grid_wards.geometry.representative_point()
    grid_wards["cx"] = centroids.x
    grid_wards["cy"] = centroids.y
    wgs_c = gpd.GeoSeries(centroids, crs=CRS_METRIC).to_crs(CRS_WGS84)
    grid_wards["lon"] = wgs_c.x.round(6)
    grid_wards["lat"] = wgs_c.y.round(6)

    logger.info("Generated %d analysis grid cells (%dm x %dm) across Cau Giay.", len(grid_wards), cell_size, cell_size)
    return grid_wards


def compute_voronoi_polygons(pois_cat: gpd.GeoDataFrame, district_geom) -> gpd.GeoDataFrame:
    """Generate bounded Voronoi (Thiessen) polygons clipped to Cau Giay district."""
    if len(pois_cat) < 4:
        return gpd.GeoDataFrame(columns=["poi_id", "name", "type_code", "area_km2", "geometry"], crs=CRS_METRIC)

    pts = np.column_stack([pois_cat.geometry.x.values, pois_cat.geometry.y.values])
    # Add 4 far bounding points so every real point has a finite Voronoi cell
    minx, miny, maxx, maxy = district_geom.bounds
    pad = 15000.0
    far_pts = np.array(
        [
            [minx - pad, miny - pad],
            [maxx + pad, miny - pad],
            [maxx + pad, maxy + pad],
            [minx - pad, maxy + pad],
        ]
    )
    all_pts = np.vstack([pts, far_pts])
    vor = Voronoi(all_pts)

    records = []
    for idx in range(len(pois_cat)):
        region_idx = vor.point_region[idx]
        vertex_indices = vor.regions[region_idx]
        if not vertex_indices or -1 in vertex_indices:
            continue
        poly = Polygon(vor.vertices[vertex_indices])
        if not poly.is_valid:
            poly = poly.buffer(0)
        clipped = poly.intersection(district_geom)
        if clipped.is_empty or clipped.area < 100.0:
            continue
        row = pois_cat.iloc[idx]
        records.append(
            {
                "poi_id": row["poi_id"],
                "name": row["name"],
                "type_code": row["type_code"],
                "in_cau_giay": bool(row["in_cau_giay"]),
                "area_km2": round(clipped.area / 1e6, 4),
                "geometry": clipped,
            }
        )

    return gpd.GeoDataFrame(records, crs=CRS_METRIC)


def build_network_graph(net_type: str) -> tuple[nx.DiGraph, gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """Load OSM GraphML, project to EPSG:32648, and prepare simple DiGraph for fast Dijkstra."""
    G_raw = ox.load_graphml(RAW_DIR / f"roads_{net_type}.graphml")
    G_proj = ox.project_graph(G_raw, to_crs=CRS_METRIC)
    nodes_gdf, edges_gdf = ox.graph_to_gdfs(G_proj, nodes=True, edges=True)

    # Build a clean simple DiGraph storing minimum edge length between (u, v)
    G_simple = nx.DiGraph()
    for node_id, row in nodes_gdf.iterrows():
        G_simple.add_node(node_id, x=float(row["x"]), y=float(row["y"]))

    if net_type == "walk":
        # Pedestrians can walk both directions on every street/alley segment
        for (u, v, _), row in edges_gdf.iterrows():
            length = float(row["length"])
            for a, b in ((u, v), (v, u)):
                if G_simple.has_edge(a, b):
                    if length < G_simple[a][b]["length"]:
                        G_simple[a][b]["length"] = length
                else:
                    G_simple.add_edge(a, b, length=length)
    else:
        # Vehicular network preserves one-way streets
        for (u, v, _), row in edges_gdf.iterrows():
            length = float(row["length"])
            if G_simple.has_edge(u, v):
                if length < G_simple[u][v]["length"]:
                    G_simple[u][v]["length"] = length
            else:
                G_simple.add_edge(u, v, length=length)

    return G_simple, nodes_gdf, edges_gdf


def compute_accessibility_for_category(
    grid: gpd.GeoDataFrame,
    pois_cat: gpd.GeoDataFrame,
    G_simple: nx.DiGraph,
    nodes_gdf: gpd.GeoDataFrame,
    edges_gdf: gpd.GeoDataFrame,
    category: str,
    district_geom,
) -> tuple[pd.DataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """Compute Euclidean distance, Multi-source Dijkstra Network distance, Buffers, and Isochrones."""
    spec = FACILITY_SPECS[category]
    logger.info("Analyzing accessibility for '%s' (%d POIs incl. +2km buffer)...", category, len(pois_cat))

    # 1. Exact Euclidean nearest facility via cKDTree
    poi_coords = np.column_stack([pois_cat.geometry.x.values, pois_cat.geometry.y.values])
    grid_coords = np.column_stack([grid["cx"].values, grid["cy"].values])
    poi_tree = cKDTree(poi_coords)
    euc_dists, euc_idx = poi_tree.query(grid_coords, k=1)

    # 2. Snap grid centroids and POIs to nearest graph nodes via cKDTree
    node_ids = nodes_gdf.index.to_numpy()
    node_coords = np.column_stack([nodes_gdf["x"].values, nodes_gdf["y"].values])
    node_tree = cKDTree(node_coords)

    grid_snap_dists, grid_node_pos = node_tree.query(grid_coords, k=1)
    grid_nodes = node_ids[grid_node_pos]

    poi_snap_dists, poi_node_pos = node_tree.query(poi_coords, k=1)
    poi_nodes = node_ids[poi_node_pos]

    # Map each source graph node to its closest POI (in case multiple POIs snap to same intersection)
    node_to_poi: Dict[int, Tuple[float, str, str]] = {}
    for i, nid in enumerate(poi_nodes):
        s_dist = float(poi_snap_dists[i])
        pid = str(pois_cat.iloc[i]["poi_id"])
        pname = str(pois_cat.iloc[i]["name"])
        if nid not in node_to_poi or s_dist < node_to_poi[nid][0]:
            node_to_poi[nid] = (s_dist, pid, pname)

    # Reverse graph for directed 'drive' so Dijkstra from target POIs finds shortest path (origin -> POI)
    G_search = G_simple.reverse(copy=False) if spec["travel_mode"] == "drive" else G_simple

    # Add a super-source node connected to each POI's snapped node with weight = poi_snap_dist
    # so multi-source Dijkstra tracks both total road+egress distance AND which POI won!
    G_aug = G_search.copy()
    super_src = -999999999
    G_aug.add_node(super_src)
    for nid, (s_dist, _, _) in node_to_poi.items():
        G_aug.add_edge(super_src, nid, length=s_dist)

    # Run single-source Dijkstra from super_src (returns distances and shortest paths to trace winning POI)
    lengths, paths = nx.single_source_dijkstra(G_aug, source=super_src, weight="length")

    net_dists = np.empty(len(grid), dtype=float)
    nearest_ids: List[str] = []
    nearest_names: List[str] = []

    for i, gnid in enumerate(grid_nodes):
        if gnid in lengths:
            # Total distance = ingress snap + road path + egress snap
            total_d = float(grid_snap_dists[i]) + float(lengths[gnid])
            # Guarantee physical triangle inequality: road route cannot be shorter than straight line
            total_d = max(total_d, float(euc_dists[i]))
            path = paths[gnid]
            winning_node = path[1] if len(path) > 1 else gnid
            _, pid, pname = node_to_poi.get(winning_node, (0.0, "", "Không xác định"))
        else:
            # Fallback if a node is unreachable due to one-way dead end
            total_d = float(euc_dists[i]) * 1.35
            pid = str(pois_cat.iloc[euc_idx[i]]["poi_id"])
            pname = str(pois_cat.iloc[euc_idx[i]]["name"])

        net_dists[i] = total_d
        nearest_ids.append(pid)
        nearest_names.append(pname)

    # 3. Distance-decay score [0, 100]: smooth Gaussian decay calibrated to QCVN thresholds
    #    At d = 0 -> 100; at d = threshold_good -> ~80-90; at d = threshold_std -> ~45-65; > threshold_max -> near 0
    sigma = spec["sigma_m"]
    scores = 100.0 * np.exp(-0.5 * (net_dists / sigma) ** 2)
    scores = np.clip(scores, 0.0, 100.0)

    travel_time_min = net_dists / spec["speed_m_per_min"]

    metrics_df = pd.DataFrame(
        {
            f"dist_{category}_euc_m": np.round(euc_dists, 1),
            f"dist_{category}_net_m": np.round(net_dists, 1),
            f"time_{category}_min": np.round(travel_time_min, 2),
            f"score_{category}": np.round(scores, 2),
            f"nearest_{category}_id": nearest_ids,
            f"nearest_{category}_name": nearest_names,
        }
    )

    # 4. Build Euclidean Buffer polygons (clipped to Cau Giay) for standard thresholds
    thresholds = [spec["threshold_good_m"], spec["threshold_std_m"]]
    buf_records = []
    for t_m in thresholds:
        union_buf = unary_union(pois_cat.geometry.buffer(t_m)).intersection(district_geom)
        buf_records.append(
            {
                "type_code": category,
                "method": "euclidean_buffer",
                "threshold_m": t_m,
                "area_km2": round(union_buf.area / 1e6, 4),
                "geometry": union_buf,
            }
        )
    buffers_gdf = gpd.GeoDataFrame(buf_records, crs=CRS_METRIC)

    # 5. Build road-hugging Network Isochrone polygons (edges whose endpoints are within threshold_m)
    edges_reset = edges_gdf.reset_index()
    u_dists = edges_reset["u"].map(lengths).fillna(np.inf).values
    v_dists = edges_reset["v"].map(lengths).fillna(np.inf).values
    edge_min_dist = np.minimum(u_dists, v_dists)

    iso_records = []
    for t_m in thresholds:
        reachable_edges = edges_reset[edge_min_dist <= t_m]
        if not reachable_edges.empty:
            # Buffer reachable street segments by 45m (typical urban block depth) to form service area polygon
            iso_poly = unary_union(reachable_edges.geometry.buffer(45.0)).intersection(district_geom)
            # Ensure isochrone stays physically bounded by the corresponding Euclidean buffer
            buf_poly = buffers_gdf[buffers_gdf["threshold_m"] == t_m].geometry.iloc[0]
            iso_poly = iso_poly.intersection(buf_poly)
        else:
            iso_poly = Polygon()
        iso_records.append(
            {
                "type_code": category,
                "method": "network_isochrone",
                "threshold_m": t_m,
                "area_km2": round(iso_poly.area / 1e6, 4) if not iso_poly.is_empty else 0.0,
                "geometry": iso_poly,
            }
        )
    isochrones_gdf = gpd.GeoDataFrame(iso_records, crs=CRS_METRIC)

    logger.info(
        "  -> '%s' mean network dist = %.0fm (Euclidean = %.0fm) | mean score = %.1f/100",
        category,
        float(net_dists.mean()),
        float(euc_dists.mean()),
        float(scores.mean()),
    )
    return metrics_df, buffers_gdf, isochrones_gdf


def compute_composite_scores_and_underserved(grid: gpd.GeoDataFrame) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """Compute CAI across all 4 weighting scenarios and cluster underserved cells."""
    for sc_key, sc_info in WEIGHT_SCENARIOS.items():
        w = sc_info["weights"]
        grid[f"cai_{sc_key}"] = (
            w["school"] * grid["score_school"]
            + w["hospital"] * grid["score_hospital"]
            + w["bus"] * grid["score_bus"]
        ).round(2)

    # Count how many of the 3 facilities exceed the QCVN standard threshold at each cell
    grid["deficits_count"] = (
        (grid["dist_school_net_m"] > FACILITY_SPECS["school"]["threshold_std_m"]).astype(int)
        + (grid["dist_hospital_net_m"] > FACILITY_SPECS["hospital"]["threshold_std_m"]).astype(int)
        + (grid["dist_bus_net_m"] > FACILITY_SPECS["bus"]["threshold_std_m"]).astype(int)
    )

    grid["is_underserved"] = (grid["cai_balanced"] < UNDERSERVED_CAI_THRESHOLD) | (grid["deficits_count"] >= 2)

    # Classification tier for cartography
    def _tier(val: float) -> str:
        if val >= 80:
            return "Rất tốt (80-100)"
        if val >= 65:
            return "Tốt (65-80)"
        if val >= 50:
            return "Trung bình (50-65)"
        if val >= 35:
            return "Kém (35-50)"
        return "Rất kém (<35)"

    grid["cai_tier"] = grid["cai_balanced"].apply(_tier)

    # Dissolve contiguous underserved cells into priority intervention zones
    low_cells = grid[grid["is_underserved"]].copy()
    if low_cells.empty:
        underserved_zones = gpd.GeoDataFrame(
            columns=["zone_id", "ward_name", "area_ha", "mean_cai", "main_deficit", "geometry"],
            crs=CRS_METRIC,
        )
    else:
        dissolved = unary_union(low_cells.geometry)
        geoms = list(dissolved.geoms) if dissolved.geom_type == "MultiPolygon" else [dissolved]
        zone_rows = []
        for idx, poly in enumerate(geoms, start=1):
            if poly.area < 15000.0:  # Ignore tiny isolated slivers < 1.5 ha
                continue
            sub = low_cells[low_cells.geometry.representative_point().within(poly)]
            if sub.empty:
                continue
            avg_s = float(sub["score_school"].mean())
            avg_h = float(sub["score_hospital"].mean())
            avg_b = float(sub["score_bus"].mean())
            deficit_map = {"Trường học": avg_s, "Bệnh viện/Y tế": avg_h, "Trạm xe buýt": avg_b}
            main_def = min(deficit_map, key=deficit_map.get)
            dom_ward = sub["ward_name"].mode().iloc[0]
            cent_wgs = gpd.GeoSeries([poly.representative_point()], crs=CRS_METRIC).to_crs(CRS_WGS84).iloc[0]
            zone_rows.append(
                {
                    "zone_id": f"VL_{idx:02d}",
                    "ward_name": dom_ward,
                    "area_ha": round(poly.area / 1e4, 2),
                    "mean_cai": round(float(sub["cai_balanced"].mean()), 1),
                    "main_deficit": main_def,
                    "center_lat": round(cent_wgs.y, 6),
                    "center_lon": round(cent_wgs.x, 6),
                    "geometry": poly,
                }
            )
        underserved_zones = (
            gpd.GeoDataFrame(zone_rows, crs=CRS_METRIC)
            .sort_values(["mean_cai", "area_ha"], ascending=[True, False])
            .reset_index(drop=True)
        )
        underserved_zones["zone_id"] = [f"VL_{i + 1:02d}" for i in range(len(underserved_zones))]

    return grid, underserved_zones


def compute_ward_summary(
    wards_m: gpd.GeoDataFrame,
    pois_m: gpd.GeoDataFrame,
    grid: gpd.GeoDataFrame,
    buffers_all: gpd.GeoDataFrame,
    isochrones_all: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """Aggregate accessibility KPIs, Buffer vs Network comparison, and rankings per ward."""
    rows = []
    pois_in = pois_m[pois_m["in_cau_giay"]].copy()

    for _, wrow in wards_m.iterrows():
        wid = wrow["ward_id"]
        wname = wrow["ward_name"]
        wgeom = wrow.geometry
        warea_m2 = wgeom.area
        warea_km2 = warea_m2 / 1e6

        g_sub = grid[grid["ward_id"] == wid]
        p_sub = pois_in[pois_in["ward_id"] == wid]

        weights = g_sub["cell_area_m2"].values
        w_sum = weights.sum() if len(weights) > 0 else 1.0

        def wmean(col: str) -> float:
            if g_sub.empty:
                return 0.0
            return float(np.average(g_sub[col].values, weights=weights))

        # Area coverage comparisons at standard QCVN threshold for each facility
        cov_stats: Dict[str, float] = {}
        for cat in ("school", "hospital", "bus"):
            std_t = FACILITY_SPECS[cat]["threshold_std_m"]
            b_poly = buffers_all[(buffers_all["type_code"] == cat) & (buffers_all["threshold_m"] == std_t)].geometry.iloc[0]
            i_poly = isochrones_all[(isochrones_all["type_code"] == cat) & (isochrones_all["threshold_m"] == std_t)].geometry.iloc[0]
            pct_buf = (wgeom.intersection(b_poly).area / warea_m2) * 100.0
            pct_net = (wgeom.intersection(i_poly).area / warea_m2) * 100.0
            cov_stats[f"pct_{cat}_std_buf"] = round(pct_buf, 1)
            cov_stats[f"pct_{cat}_std_net"] = round(pct_net, 1)
            cov_stats[f"overest_{cat}_pct"] = round(max(0.0, pct_buf - pct_net), 1)

        pct_underserved = (
            float(g_sub.loc[g_sub["is_underserved"], "cell_area_m2"].sum()) / w_sum * 100.0
            if not g_sub.empty
            else 0.0
        )

        n_school = int((p_sub["type_code"] == "school").sum())
        n_hosp = int((p_sub["type_code"] == "hospital").sum())
        n_bus = int((p_sub["type_code"] == "bus").sum())

        rows.append(
            {
                "ward_id": wid,
                "ward_name": wname,
                "area_km2": round(warea_km2, 3),
                "population_est": int(wrow["population_est"]),
                "count_school": n_school,
                "count_hospital": n_hosp,
                "count_bus": n_bus,
                "poi_density_per_km2": round((n_school + n_hosp + n_bus) / warea_km2, 2),
                "mean_dist_school_net_m": round(wmean("dist_school_net_m"), 1),
                "mean_dist_school_euc_m": round(wmean("dist_school_euc_m"), 1),
                "mean_dist_hospital_net_m": round(wmean("dist_hospital_net_m"), 1),
                "mean_dist_hospital_euc_m": round(wmean("dist_hospital_euc_m"), 1),
                "mean_dist_bus_net_m": round(wmean("dist_bus_net_m"), 1),
                "mean_dist_bus_euc_m": round(wmean("dist_bus_euc_m"), 1),
                "mean_score_school": round(wmean("score_school"), 1),
                "mean_score_hospital": round(wmean("score_hospital"), 1),
                "mean_score_bus": round(wmean("score_bus"), 1),
                "mean_cai_balanced": round(wmean("cai_balanced"), 1),
                "mean_cai_young_family": round(wmean("cai_young_family"), 1),
                "mean_cai_elderly": round(wmean("cai_elderly"), 1),
                "mean_cai_student": round(wmean("cai_student"), 1),
                "pct_area_underserved": round(pct_underserved, 1),
                **cov_stats,
                "geometry": wgeom,
            }
        )

    summary_gdf = gpd.GeoDataFrame(rows, crs=CRS_METRIC)
    summary_gdf = summary_gdf.sort_values("mean_cai_balanced", ascending=False).reset_index(drop=True)
    summary_gdf["rank_accessibility"] = np.arange(1, len(summary_gdf) + 1)
    return summary_gdf


def main() -> None:
    ensure_directories()

    district_m = gpd.read_file(GPKG_PATH, layer="district")
    wards_m = gpd.read_file(GPKG_PATH, layer="wards")
    pois_m = gpd.read_file(GPKG_PATH, layer="poi_facilities")
    district_geom = unary_union(district_m.geometry)

    grid = build_regular_grid(wards_m, cell_size=GRID_SIZE_M)

    # Build projected simple road networks
    G_walk, walk_nodes, walk_edges = build_network_graph("walk")
    G_drive, drive_nodes, drive_edges = build_network_graph("drive")

    network_map = {
        "walk": (G_walk, walk_nodes, walk_edges),
        "drive": (G_drive, drive_nodes, drive_edges),
    }

    buffer_layers: List[gpd.GeoDataFrame] = []
    iso_layers: List[gpd.GeoDataFrame] = []
    voronoi_layers: List[gpd.GeoDataFrame] = []

    for cat in ("school", "hospital", "bus"):
        pois_cat = pois_m[pois_m["type_code"] == cat].reset_index(drop=True)
        mode = FACILITY_SPECS[cat]["travel_mode"]
        G_simple, nodes_gdf, edges_gdf = network_map[mode]

        metrics_df, buf_gdf, iso_gdf = compute_accessibility_for_category(
            grid=grid,
            pois_cat=pois_cat,
            G_simple=G_simple,
            nodes_gdf=nodes_gdf,
            edges_gdf=edges_gdf,
            category=cat,
            district_geom=district_geom,
        )
        for col in metrics_df.columns:
            grid[col] = metrics_df[col].values

        buffer_layers.append(buf_gdf)
        iso_layers.append(iso_gdf)
        voronoi_layers.append(compute_voronoi_polygons(pois_cat, district_geom))

    buffers_all = gpd.GeoDataFrame(pd.concat(buffer_layers, ignore_index=True), crs=CRS_METRIC)
    isochrones_all = gpd.GeoDataFrame(pd.concat(iso_layers, ignore_index=True), crs=CRS_METRIC)
    voronoi_all = gpd.GeoDataFrame(pd.concat(voronoi_layers, ignore_index=True), crs=CRS_METRIC)

    grid, underserved_zones = compute_composite_scores_and_underserved(grid)
    ward_summary = compute_ward_summary(wards_m, pois_m, grid, buffers_all, isochrones_all)

    # Persist all analytical layers to GeoPackage
    grid.to_file(GPKG_PATH, layer="accessibility_grid", driver="GPKG")
    buffers_all.to_file(GPKG_PATH, layer="service_buffers", driver="GPKG")
    isochrones_all.to_file(GPKG_PATH, layer="service_isochrones", driver="GPKG")
    voronoi_all.to_file(GPKG_PATH, layer="voronoi_zones", driver="GPKG")
    underserved_zones.to_file(GPKG_PATH, layer="underserved_zones", driver="GPKG")
    ward_summary.to_file(GPKG_PATH, layer="ward_summary", driver="GPKG")

    # Export CSV summary tables for report & slides
    ward_csv = ward_summary.drop(columns=["geometry"])
    ward_csv.to_csv(TABLES_DIR / "ward_accessibility_summary.csv", index=False, encoding="utf-8-sig")

    if not underserved_zones.empty:
        underserved_zones.drop(columns=["geometry"]).to_csv(
            TABLES_DIR / "underserved_priority_zones.csv", index=False, encoding="utf-8-sig"
        )

    # Method comparison table (Buffer vs Network Isochrone across district)
    dist_area_km2 = district_geom.area / 1e6
    comp_rows = []
    for cat in ("school", "hospital", "bus"):
        for t_m in (FACILITY_SPECS[cat]["threshold_good_m"], FACILITY_SPECS[cat]["threshold_std_m"]):
            b_area = float(buffers_all[(buffers_all["type_code"] == cat) & (buffers_all["threshold_m"] == t_m)]["area_km2"].iloc[0])
            i_area = float(isochrones_all[(isochrones_all["type_code"] == cat) & (isochrones_all["threshold_m"] == t_m)]["area_km2"].iloc[0])
            comp_rows.append(
                {
                    "facility_type": FACILITY_SPECS[cat]["type_name"],
                    "threshold_m": int(t_m),
                    "buffer_area_km2": b_area,
                    "buffer_pct": round(b_area / dist_area_km2 * 100, 1),
                    "network_area_km2": i_area,
                    "network_pct": round(i_area / dist_area_km2 * 100, 1),
                    "overestimation_pct": round(max(0.0, (b_area - i_area) / dist_area_km2 * 100), 1),
                }
            )
    pd.DataFrame(comp_rows).to_csv(
        TABLES_DIR / "buffer_vs_network_comparison.csv", index=False, encoding="utf-8-sig"
    )

    logger.info("Step 3 (Spatial accessibility analysis) completed successfully.")
    logger.info("\n=== TOP WARD RANKINGS (CAI Balanced) ===\n%s", ward_csv[["rank_accessibility", "ward_name", "mean_cai_balanced", "mean_score_school", "mean_score_hospital", "mean_score_bus", "pct_area_underserved"]].to_string(index=False))


if __name__ == "__main__":
    main()
