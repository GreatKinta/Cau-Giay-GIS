"""FastAPI GIS Backend serving 3NF GeoPackage layers, statistics, and live Dijkstra routing
for the React + MapLibre GL JS 3D WebGIS application.

Run locally:
    .venv\\Scripts\\uvicorn.exe backend.api:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import geopandas as gpd
import networkx as nx
import numpy as np
import osmnx as ox
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from scipy.spatial import cKDTree
from shapely.geometry import Point

from src.config import (
    CRS_METRIC,
    CRS_WGS84,
    DISTRICT_CENTER_LATLON,
    FACILITY_SPECS,
    GPKG_PATH,
    LANDMARKS,
    RAW_DIR,
    ROOT_DIR,
    TABLES_DIR,
    UNDERSERVED_CAI_THRESHOLD,
    WEIGHT_SCENARIOS,
)

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"


def _round_coords(obj: Any, ndigits: int = 5) -> Any:
    if isinstance(obj, float):
        return round(obj, ndigits)
    if isinstance(obj, list):
        return [_round_coords(x, ndigits) for x in obj]
    if isinstance(obj, tuple):
        return [_round_coords(x, ndigits) for x in obj]
    return obj


def _gdf_to_geojson_bytes(
    gdf: gpd.GeoDataFrame,
    keep_cols: Optional[List[str]] = None,
    simplify_m: float = 0.0,
) -> bytes:
    """Convert a GeoDataFrame to compact, simplified, 5-decimal WGS84 GeoJSON bytes for fast WebGL rendering."""
    sub = gdf[keep_cols].copy() if keep_cols else gdf.copy()
    if simplify_m > 0 and sub.crs is not None and sub.crs.to_string() == CRS_METRIC:
        sub["geometry"] = sub.geometry.simplify(simplify_m, preserve_topology=True)
    if sub.crs is not None and sub.crs.to_string() != CRS_WGS84:
        sub = sub.to_crs(CRS_WGS84)
    for col in sub.columns:
        if col == "geometry":
            continue
        if pd.api.types.is_numeric_dtype(sub[col]):
            sub[col] = sub[col].replace([np.inf, -np.inf], np.nan).fillna(0)
            if pd.api.types.is_float_dtype(sub[col]):
                sub[col] = sub[col].round(2)
        elif pd.api.types.is_bool_dtype(sub[col]):
            sub[col] = sub[col].astype(bool)
        else:
            sub[col] = sub[col].fillna("").astype(str)

    fc = json.loads(sub.to_json(drop_id=True))
    for feat in fc.get("features", []):
        geom = feat.get("geometry")
        if geom and "coordinates" in geom:
            geom["coordinates"] = _round_coords(geom["coordinates"], 5)
    return json.dumps(fc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class GISDataStore:
    """In-memory spatial store backed by cau_giay_gis.gpkg and projected road networks."""

    def __init__(self) -> None:
        self.loaded = False
        self.geojson_cache: Dict[str, bytes] = {}
        self.grid_m: Optional[gpd.GeoDataFrame] = None
        self.pois_m: Optional[gpd.GeoDataFrame] = None
        self.wards_m: Optional[gpd.GeoDataFrame] = None
        self.summary_payload: Dict[str, Any] = {}
        self.routing_engines: Dict[str, Dict[str, Any]] = {}

    def load(self) -> None:
        if self.loaded:
            return
        if not GPKG_PATH.exists():
            raise RuntimeError(f"GeoPackage database not found at {GPKG_PATH}. Run pipeline first.")

        logger.info("Loading GeoPackage layers into FastAPI GIS memory store...")
        district_m = gpd.read_file(GPKG_PATH, layer="district")
        wards_m = gpd.read_file(GPKG_PATH, layer="wards")
        ward_summary_m = gpd.read_file(GPKG_PATH, layer="ward_summary")
        pois_m = gpd.read_file(GPKG_PATH, layer="poi_facilities")
        grid_m = gpd.read_file(GPKG_PATH, layer="accessibility_grid")
        buffers_m = gpd.read_file(GPKG_PATH, layer="service_buffers")
        isochrones_m = gpd.read_file(GPKG_PATH, layer="service_isochrones")
        voronoi_m = gpd.read_file(GPKG_PATH, layer="voronoi_zones")
        underserved_m = gpd.read_file(GPKG_PATH, layer="underserved_zones")

        self.wards_m = wards_m
        self.pois_m = pois_m
        self.grid_m = grid_m

        # Pre-serialize compact, simplified WGS84 GeoJSON layers for instant WebGL rendering
        self.geojson_cache["district"] = _gdf_to_geojson_bytes(district_m, simplify_m=4.0)
        self.geojson_cache["wards"] = _gdf_to_geojson_bytes(
            ward_summary_m,
            keep_cols=["ward_id", "ward_name", "rank_accessibility", "mean_cai_balanced", "area_km2", "geometry"],
            simplify_m=4.0,
        )
        self.geojson_cache["pois"] = _gdf_to_geojson_bytes(
            pois_m,
            keep_cols=[
                "poi_id",
                "name",
                "type_code",
                "ward_name",
                "in_cau_giay",
                "lon",
                "lat",
                "geometry",
            ],
        )
        self.geojson_cache["grid"] = _gdf_to_geojson_bytes(
            grid_m,
            keep_cols=[
                "ward_name",
                "score_school",
                "score_hospital",
                "score_bus",
                "geometry",
            ],
            simplify_m=3.0,
        )
        self.geojson_cache["buffers"] = _gdf_to_geojson_bytes(buffers_m, simplify_m=10.0)
        self.geojson_cache["isochrones"] = _gdf_to_geojson_bytes(isochrones_m, simplify_m=12.0)
        self.geojson_cache["voronoi"] = _gdf_to_geojson_bytes(voronoi_m, simplify_m=4.0)
        self.geojson_cache["underserved"] = _gdf_to_geojson_bytes(underserved_m, simplify_m=6.0)

        # Build summary JSON payload
        ward_df = ward_summary_m.drop(columns=["geometry"]).sort_values("rank_accessibility")
        comp_path = TABLES_DIR / "buffer_vs_network_comparison.csv"
        comp_records = pd.read_csv(comp_path).to_dict(orient="records") if comp_path.exists() else []
        uz_records = underserved_m.drop(columns=["geometry"]).to_dict(orient="records") if not underserved_m.empty else []

        # Compute district-level weighted means
        w_area = grid_m["cell_area_m2"].values
        pois_in = pois_m[pois_m["in_cau_giay"]]

        self.summary_payload = {
            "center": {"lat": DISTRICT_CENTER_LATLON[0], "lon": DISTRICT_CENTER_LATLON[1]},
            "district_metrics": {
                "total_area_km2": round(float(wards_m["area_km2"].sum()), 3),
                "ward_count": int(len(wards_m)),
                "grid_cell_count": int(len(grid_m)),
                "poi_counts_in_district": {
                    "school": int((pois_in["type_code"] == "school").sum()),
                    "hospital": int((pois_in["type_code"] == "hospital").sum()),
                    "bus": int((pois_in["type_code"] == "bus").sum()),
                },
                "poi_counts_total_with_buffer": {
                    "school": int((pois_m["type_code"] == "school").sum()),
                    "hospital": int((pois_m["type_code"] == "hospital").sum()),
                    "bus": int((pois_m["type_code"] == "bus").sum()),
                },
                "mean_cai_balanced": round(float(np.average(grid_m["cai_balanced"], weights=w_area)), 1),
                "mean_dist_school_m": round(float(np.average(grid_m["dist_school_net_m"], weights=w_area)), 1),
                "mean_dist_hospital_m": round(float(np.average(grid_m["dist_hospital_net_m"], weights=w_area)), 1),
                "mean_dist_bus_m": round(float(np.average(grid_m["dist_bus_net_m"], weights=w_area)), 1),
                "underserved_threshold": UNDERSERVED_CAI_THRESHOLD,
            },
            "wards": ward_df.to_dict(orient="records"),
            "buffer_vs_network": comp_records,
            "underserved_zones": uz_records,
            "landmarks": LANDMARKS,
            "scenarios": WEIGHT_SCENARIOS,
            "facility_specs": FACILITY_SPECS,
        }

        # Load projected road networks for live Dijkstra routing
        logger.info("Loading walk & drive road networks for live shortest-path routing...")
        for net_type in ("walk", "drive"):
            G_raw = ox.load_graphml(RAW_DIR / f"roads_{net_type}.graphml")
            G_proj = ox.project_graph(G_raw, to_crs=CRS_METRIC)
            nodes_gdf, edges_gdf = ox.graph_to_gdfs(G_proj, nodes=True, edges=True)

            G_simple = nx.DiGraph()
            for nid, row in nodes_gdf.iterrows():
                G_simple.add_node(nid, x=float(row["x"]), y=float(row["y"]))

            if net_type == "walk":
                for (u, v, _), row in edges_gdf.iterrows():
                    length = float(row["length"])
                    for a, b in ((u, v), (v, u)):
                        if not G_simple.has_edge(a, b) or length < G_simple[a][b]["length"]:
                            G_simple.add_edge(a, b, length=length)
            else:
                for (u, v, _), row in edges_gdf.iterrows():
                    length = float(row["length"])
                    if not G_simple.has_edge(u, v) or length < G_simple[u][v]["length"]:
                        G_simple.add_edge(u, v, length=length)

            nodes_wgs = nodes_gdf.to_crs(CRS_WGS84)
            node_lon_lat = {
                nid: (round(float(geom.x), 6), round(float(geom.y), 6))
                for nid, geom in zip(nodes_wgs.index, nodes_wgs.geometry)
            }
            node_ids = nodes_gdf.index.to_numpy()
            node_coords = np.column_stack([nodes_gdf["x"].values, nodes_gdf["y"].values])
            tree = cKDTree(node_coords)

            self.routing_engines[net_type] = {
                "graph": G_simple,
                "node_ids": node_ids,
                "node_lon_lat": node_lon_lat,
                "tree": tree,
            }

        self.loaded = True
        logger.info("FastAPI GIS store ready.")

    def route_to_poi(
        self, click_lat: float, click_lon: float, pt_m: Point, target_poi: pd.Series, net_type: str
    ) -> Tuple[List[List[float]], float]:
        """Compute GeoJSON [lon, lat] shortest path polyline and distance in meters."""
        eng = self.routing_engines[net_type]
        poi_m = target_poi.geometry

        d1, idx1 = eng["tree"].query([pt_m.x, pt_m.y])
        d2, idx2 = eng["tree"].query([poi_m.x, poi_m.y])
        src_node = eng["node_ids"][idx1]
        dst_node = eng["node_ids"][idx2]

        try:
            path_nodes = nx.shortest_path(eng["graph"], source=src_node, target=dst_node, weight="length")
            path_len = float(nx.path_weight(eng["graph"], path_nodes, weight="length"))
            coords = [[round(click_lon, 6), round(click_lat, 6)]]
            node_ll = eng["node_lon_lat"]
            for nid in path_nodes:
                lon, lat = node_ll[nid]
                coords.append([lon, lat])
            coords.append([round(float(target_poi["lon"]), 6), round(float(target_poi["lat"]), 6)])
            total_dist = max(float(d1 + path_len + d2), float(pt_m.distance(poi_m)))
            return coords, round(total_dist, 1)
        except Exception:
            euc_d = float(pt_m.distance(poi_m))
            coords = [
                [round(click_lon, 6), round(click_lat, 6)],
                [round(float(target_poi["lon"]), 6), round(float(target_poi["lat"]), 6)],
            ]
            return coords, round(euc_d, 1)

    def query_point(self, lat: float, lon: float) -> Dict[str, Any]:
        """Execute two-way spatial query + 3 live Dijkstra routes for any clicked coordinate."""
        pt_m = gpd.GeoSeries([Point(lon, lat)], crs=CRS_WGS84).to_crs(CRS_METRIC).iloc[0]
        hit = self.grid_m[self.grid_m.contains(pt_m)]
        if hit.empty:
            dists = self.grid_m.geometry.distance(pt_m)
            min_d = float(dists.min())
            in_district = min_d <= 150.0
            row = self.grid_m.loc[dists.idxmin()]
        else:
            in_district = True
            row = hit.iloc[0]

        nearest_info: Dict[str, Any] = {}
        route_features: List[Dict[str, Any]] = []

        if in_district:
            for cat in ("school", "hospital", "bus"):
                spec = FACILITY_SPECS[cat]
                pid = str(row[f"nearest_{cat}_id"])
                matched = self.pois_m[self.pois_m["poi_id"] == pid]
                if matched.empty:
                    continue
                target = matched.iloc[0]
                coords, dist_m = self.route_to_poi(lat, lon, pt_m, target, spec["travel_mode"])
                time_min = round(dist_m / spec["speed_m_per_min"], 1)
                score = round(float(row[f"score_{cat}"]), 1)
                meets_std = dist_m <= spec["threshold_std_m"]

                nearest_info[cat] = {
                    "poi_id": pid,
                    "name": str(target["name"]),
                    "type_name": spec["type_name"],
                    "ward_name": str(target["ward_name"]),
                    "in_cau_giay": bool(target["in_cau_giay"]),
                    "dist_net_m": dist_m,
                    "dist_euc_m": round(float(pt_m.distance(target.geometry)), 1),
                    "time_min": time_min,
                    "travel_mode": spec["travel_mode"],
                    "score": score,
                    "meets_qcvn": meets_std,
                    "threshold_std_m": spec["threshold_std_m"],
                    "lat": float(target["lat"]),
                    "lon": float(target["lon"]),
                    "color": spec["color"],
                }

                route_features.append(
                    {
                        "type": "Feature",
                        "properties": {
                            "type_code": cat,
                            "type_name": spec["type_name"],
                            "target_name": str(target["name"]),
                            "dist_net_m": dist_m,
                            "time_min": time_min,
                            "color": spec["color"],
                        },
                        "geometry": {
                            "type": "LineString",
                            "coordinates": coords,
                        },
                    }
                )

        return {
            "in_district": in_district,
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "ward_id": str(row["ward_id"]) if in_district else None,
            "ward_name": str(row["ward_name"]) if in_district else "Ngoài quận Cầu Giấy",
            "scores": {
                "school": round(float(row["score_school"]), 1),
                "hospital": round(float(row["score_hospital"]), 1),
                "bus": round(float(row["score_bus"]), 1),
                "cai_balanced": round(float(row["cai_balanced"]), 1),
                "cai_young_family": round(float(row["cai_young_family"]), 1),
                "cai_elderly": round(float(row["cai_elderly"]), 1),
                "cai_student": round(float(row["cai_student"]), 1),
            }
            if in_district
            else None,
            "nearest": nearest_info,
            "routes_geojson": {
                "type": "FeatureCollection",
                "features": route_features,
            },
        }


store = GISDataStore()


@asynccontextmanager
async def lifespan(app: FastAPI):
    store.load()
    yield


app = FastAPI(
    title="Cau Giay Urban Accessibility GIS API",
    description="REST & GeoJSON API serving 3NF GeoPackage spatial layers and live Dijkstra routing.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    store.load()
    return {
        "status": "ok",
        "gpkg": str(GPKG_PATH.name),
        "grid_cells": len(store.grid_m),
        "pois": len(store.pois_m),
        "wards": len(store.wards_m),
    }


@app.get("/api/layers/district")
def get_district():
    store.load()
    return Response(content=store.geojson_cache["district"], media_type="application/geo+json")


@app.get("/api/layers/wards")
def get_wards():
    store.load()
    return Response(content=store.geojson_cache["wards"], media_type="application/geo+json")


@app.get("/api/layers/pois")
def get_pois():
    store.load()
    return Response(content=store.geojson_cache["pois"], media_type="application/geo+json")


@app.get("/api/layers/grid")
def get_grid():
    store.load()
    return Response(content=store.geojson_cache["grid"], media_type="application/geo+json")


@app.get("/api/layers/analysis/{layer_type}")
def get_analysis_layer(layer_type: str):
    store.load()
    if layer_type not in ("buffers", "isochrones", "voronoi", "underserved"):
        raise HTTPException(status_code=404, detail=f"Unknown analysis layer: {layer_type}")
    return Response(content=store.geojson_cache[layer_type], media_type="application/geo+json")


@app.get("/api/stats/summary")
def get_summary():
    store.load()
    return JSONResponse(content=store.summary_payload)


@app.get("/api/query/point")
def query_point(
    lat: float = Query(..., ge=20.8, le=21.3, description="WGS84 Latitude"),
    lon: float = Query(..., ge=105.5, le=106.1, description="WGS84 Longitude"),
):
    store.load()
    return JSONResponse(content=store.query_point(lat=lat, lon=lon))


# Serve React production build when available
if FRONTEND_DIST.exists() and (FRONTEND_DIST / "index.html").exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    def serve_react_spa(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
