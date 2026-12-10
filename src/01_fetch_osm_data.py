"""Step 1: Fetch & extract real-world spatial data for Cau Giay District (+2km edge buffer).

Data sources (100% official open geospatial bulk distributions):
  1. Administrative boundaries (Cau Giay District & 8 traditional wards):
     GADM v4.1 Vietnam GeoPackage (geodata.ucdavis.edu).
  2. Road networks ('walk' and 'drive') & 3 essential facility layers (Schools, Hospitals/Clinics, Bus Stops):
     Geofabrik official OpenStreetMap Vietnam extract (vietnam-latest.osm.pbf), clipped locally
     with `osmium` to the Cau Giay +2km edge-effect buffer and built into topological graphs via OSMnx.
"""

from __future__ import annotations

import logging
import os
import unicodedata
from pathlib import Path
from typing import Dict, List, Set

import geopandas as gpd
import osmium
import osmnx as ox
import pandas as pd
import requests
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.ops import polygonize, unary_union

from src.config import (
    CRS_METRIC,
    CRS_WGS84,
    EDGE_BUFFER_M,
    OSM_NEW_WARD_REL_IDS,
    RAW_DIR,
    WARD_POPULATION_REF,
    ensure_directories,
)

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

OVERPASS_FR_URL = "https://overpass.openstreetmap.fr/api/interpreter"
GEOFABRIK_VNM_URL = "https://download.geofabrik.de/asia/vietnam-latest.osm.pbf"

# Allow passing an external cached PBF path (e.g., scratch folder) so the 320MB PBF stays outside the repo
DEFAULT_SCRATCH_PBF = Path(
    os.environ.get(
        "OSM_PBF_PATH",
        r"C:\Users\dvanl\.gemini\antigravity\brain\3889e12c-5b76-4cd0-a0a5-70f2acc4010f\scratch\vietnam-latest.osm.pbf",
    )
)

# Highway filters matching OSMnx 'walk' and 'drive' semantics
WALK_HIGHWAYS = {
    "residential", "living_street", "service", "unclassified", "tertiary", "tertiary_link",
    "secondary", "secondary_link", "primary", "primary_link", "footway", "pedestrian",
    "path", "steps", "track", "cycleway", "corridor", "road",
}
DRIVE_HIGHWAYS = {
    "motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link",
    "secondary", "secondary_link", "tertiary", "tertiary_link", "unclassified",
    "residential", "living_street", "service", "road",
}


def _norm_vn(text: str) -> str:
    s = unicodedata.normalize("NFD", str(text).lower())
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = s.replace("đ", "d").replace("phuong", "").replace("quan", "").strip()
    return " ".join(s.split())


def _canonical_ward_name(raw_name: str) -> str:
    norm_raw = _norm_vn(raw_name)
    for expected in EXPECTED_WARDS:
        if _norm_vn(expected) == norm_raw or _norm_vn(expected).replace(" ", "") == norm_raw.replace(" ", ""):
            return expected
    return str(raw_name).strip()


def _largest_polygon(geom):
    if isinstance(geom, (Polygon, MultiPolygon)):
        return geom
    polys = [g for g in getattr(geom, "geoms", []) if isinstance(g, (Polygon, MultiPolygon))]
    return unary_union(polys) if polys else None


def fetch_district_and_wards_osm_2026() -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """Fetch the 3 post-2025 restructured wards (Cau Giay, Nghia Do, Yen Hoa) from OpenStreetMap
    (cached locally in data/raw/osm_3_new_wards.json for offline reproducibility).
    """
    import json

    cache_file = RAW_DIR / "osm_3_new_wards.json"
    if cache_file.exists():
        logger.info("Using cached 3-ward OSM 2026 boundary JSON: %s", cache_file)
        data = json.loads(cache_file.read_text(encoding="utf-8"))
    else:
        rel_clause = "".join(f"rel({rid});" for rid in OSM_NEW_WARD_REL_IDS.values())
        q = f"[out:json][timeout:40];({rel_clause});out geom;"
        logger.info("Fetching 3 post-2025 Cau Giay wards from OpenStreetMap (%s)...", OVERPASS_FR_URL)
        resp = requests.post(
            OVERPASS_FR_URL,
            data={"data": q},
            headers={"User-Agent": "CauGiay-Urban-Accessibility-GIS/2.0 (EPU)"},
            timeout=45,
        )
        resp.raise_for_status()
        data = resp.json()
        cache_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    id_to_clean = {v: k for k, v in OSM_NEW_WARD_REL_IDS.items()}
    rows = []
    for elem in data.get("elements", []):
        rid = int(elem["id"])
        clean_name = id_to_clean.get(rid, str(elem.get("tags", {}).get("name", "")).replace("Phường ", "").strip())
        lines = []
        for member in elem.get("members", []):
            if member.get("type") == "way" and member.get("geometry"):
                coords = [(pt["lon"], pt["lat"]) for pt in member["geometry"]]
                if len(coords) >= 2:
                    lines.append(LineString(coords))
        polys = list(polygonize(lines))
        if not polys:
            raise RuntimeError(f"Failed to polygonize OSM relation {rid} ({clean_name})")
        geom = _largest_polygon(unary_union(polys).buffer(0))
        rows.append(
            {
                "ward_name": clean_name,
                "population_est": WARD_POPULATION_REF.get(clean_name, 100000),
                "geometry": geom,
            }
        )

    wards_gdf = gpd.GeoDataFrame(rows, crs=CRS_WGS84).sort_values("ward_name").reset_index(drop=True)
    wards_gdf["ward_id"] = [f"CG_{i + 1:02d}" for i in range(len(wards_gdf))]
    wards_gdf = wards_gdf[["ward_id", "ward_name", "population_est", "geometry"]]

    district_poly = _largest_polygon(unary_union(wards_gdf.geometry).buffer(0))
    district_gdf = gpd.GeoDataFrame(
        [{"district_name": "Khu vực Cầu Giấy (3 phường mới)", "geometry": district_poly}],
        crs=CRS_WGS84,
    )

    area_km2 = float(district_gdf.to_crs(CRS_METRIC).geometry.area.iloc[0]) / 1e6
    logger.info(
        "Extracted 3 post-2025 wards from OSM: %.3f km² | %s",
        area_km2,
        ", ".join(wards_gdf["ward_name"].tolist()),
    )
    return district_gdf, wards_gdf


def ensure_vietnam_pbf() -> Path:
    """Locate or download Geofabrik Vietnam OSM PBF."""
    if DEFAULT_SCRATCH_PBF.exists() and DEFAULT_SCRATCH_PBF.stat().st_size > 100_000_000:
        logger.info("Using cached Geofabrik Vietnam PBF: %s", DEFAULT_SCRATCH_PBF)
        return DEFAULT_SCRATCH_PBF

    local_pbf = RAW_DIR / "vietnam-latest.osm.pbf"
    if local_pbf.exists() and local_pbf.stat().st_size > 100_000_000:
        logger.info("Using local Geofabrik Vietnam PBF: %s", local_pbf)
        return local_pbf

    logger.info("Downloading Geofabrik Vietnam OSM PBF (~320 MB) to %s...", local_pbf)
    with requests.get(GEOFABRIK_VNM_URL, stream=True, timeout=300) as resp:
        resp.raise_for_status()
        with open(local_pbf, "wb") as f:
            for chunk in resp.iter_content(chunk_size=1024 * 512):
                if chunk:
                    f.write(chunk)
    return local_pbf


def _classify_poi(tags) -> str | None:
    """Classify an OSM element into 'school', 'hospital', or 'bus' (or None)."""
    amenity = tags.get("amenity", "")
    healthcare = tags.get("healthcare", "")
    highway = tags.get("highway", "")
    pt = tags.get("public_transport", "")
    bus = tags.get("bus", "")
    railway = tags.get("railway", "")
    subway = tags.get("subway", "")

    if amenity in ("school", "kindergarten"):
        return "school"
    if amenity in ("hospital", "clinic") or healthcare in ("hospital", "clinic", "centre"):
        return "hospital"
    if highway == "bus_stop":
        return "bus"
    if pt in ("platform", "stop_position") and bus == "yes" and subway != "yes" and railway not in ("station", "stop", "platform"):
        return "bus"
    return None


def _extract_poi_record(osm_id: str, tags, category: str, geom) -> Dict:
    name = tags.get("name:vi") or tags.get("name") or tags.get("official_name") or tags.get("short_name") or ""
    sub_cat = tags.get("amenity") or tags.get("healthcare") or tags.get("highway") or tags.get("public_transport") or category
    operator = tags.get("operator") or tags.get("operator:type") or tags.get("network") or ""
    address = tags.get("addr:full") or tags.get("addr:street") or ""
    return {
        "osm_id": osm_id,
        "name": str(name).strip(),
        "type_code": category,
        "sub_category": str(sub_cat).strip(),
        "operator": str(operator).strip(),
        "address": str(address).strip(),
        "geometry": geom,
    }


def _xml_escape(s: str) -> str:
    return (
        str(s)
        .replace("&", "&amp;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


class CauGiayOSMExtractor(osmium.SimpleHandler):
    """Single-pass Osmium handler extracting both POIs and road ways inside Cau Giay +2km bbox."""

    def __init__(self, bbox: tuple[float, float, float, float], buffer_poly):
        super().__init__()
        self.minx, self.miny, self.maxx, self.maxy = bbox
        self.buffer_poly = buffer_poly
        self.pois: Dict[str, List[Dict]] = {"school": [], "hospital": [], "bus": []}

        # Store filtered road ways & referenced nodes for XML export to OSMnx
        self.walk_ways: List[tuple[int, List[int], Dict[str, str]]] = []
        self.drive_ways: List[tuple[int, List[int], Dict[str, str]]] = []
        self.walk_nodes: Dict[int, tuple[float, float]] = {}
        self.drive_nodes: Dict[int, tuple[float, float]] = {}

    def _in_bbox(self, lon: float, lat: float) -> bool:
        return self.minx <= lon <= self.maxx and self.miny <= lat <= self.maxy

    def node(self, n):
        if not n.location.valid():
            return
        lon, lat = n.location.lon, n.location.lat
        if not self._in_bbox(lon, lat):
            return
        cat = _classify_poi(n.tags)
        if cat is not None:
            pt = Point(lon, lat)
            if self.buffer_poly.contains(pt):
                self.pois[cat].append(_extract_poi_record(f"node/{n.id}", n.tags, cat, pt))

    def way(self, w):
        if len(w.nodes) < 2:
            return
        # Fast bounding check using first/middle/last node locations
        coords = []
        node_refs = []
        any_inside = False
        for nd in w.nodes:
            if not nd.location.valid():
                continue
            lon, lat = nd.location.lon, nd.location.lat
            coords.append((lon, lat))
            node_refs.append(nd.ref)
            if self._in_bbox(lon, lat):
                any_inside = True

        if not any_inside or len(coords) < 2:
            return

        # 1. Check POI (closed polygon campuses or platforms)
        cat = _classify_poi(w.tags)
        if cat is not None:
            geom = Polygon(coords) if (len(coords) >= 4 and coords[0] == coords[-1]) else LineString(coords)
            rep_pt = geom.representative_point()
            if self.buffer_poly.contains(rep_pt):
                self.pois[cat].append(_extract_poi_record(f"way/{w.id}", w.tags, cat, geom))

        # 2. Check Road Network
        hw = w.tags.get("highway")
        if not hw:
            return

        line = LineString(coords)
        if not line.intersects(self.buffer_poly):
            return

        access = w.tags.get("access", "")
        if access == "private":
            return

        keep_tags = {
            k: w.tags[k]
            for k in ("highway", "name", "oneway", "lanes", "maxspeed", "bridge", "tunnel", "junction", "service", "foot", "motor_vehicle")
            if k in w.tags
        }

        if hw in WALK_HIGHWAYS and w.tags.get("foot", "") != "no":
            self.walk_ways.append((w.id, node_refs, keep_tags))
            for ref, (lon, lat) in zip(node_refs, coords):
                self.walk_nodes[ref] = (lon, lat)

        if hw in DRIVE_HIGHWAYS and w.tags.get("motor_vehicle", "") != "no":
            # Exclude private parking aisles / driveways from vehicular routing
            if hw == "service" and w.tags.get("service", "") in ("parking_aisle", "driveway", "private"):
                return
            self.drive_ways.append((w.id, node_refs, keep_tags))
            for ref, (lon, lat) in zip(node_refs, coords):
                self.drive_nodes[ref] = (lon, lat)


def _write_osm_xml(out_xml: Path, nodes: Dict[int, tuple[float, float]], ways: List[tuple[int, List[int], Dict[str, str]]]) -> None:
    """Write minimal valid OSM XML compatible with osmnx.graph_from_xml()."""
    with open(out_xml, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
        f.write('<osm version="0.6" generator="CauGiay-GIS-Osmium">\n')
        for nid, (lon, lat) in nodes.items():
            f.write(f'  <node id="{nid}" lat="{lat:.7f}" lon="{lon:.7f}"/>\n')
        for wid, refs, tags in ways:
            f.write(f'  <way id="{wid}">\n')
            for ref in refs:
                f.write(f'    <nd ref="{ref}"/>\n')
            for k, v in tags.items():
                f.write(f'    <tag k="{_xml_escape(k)}" v="{_xml_escape(v)}"/>\n')
            f.write("  </way>\n")
        f.write("</osm>\n")


def extract_osm_local(pbf_path: Path, buffer_poly) -> None:
    """Extract road graphs and 3 POI layers locally from Geofabrik PBF using Osmium C++ KeyFilter + OSMnx."""
    minx, miny, maxx, maxy = buffer_poly.bounds
    logger.info("Scanning %s with Osmium C++ KeyFilter (bbox=%s)...", pbf_path.name, [round(v, 4) for v in (minx, miny, maxx, maxy)])

    pois: Dict[str, List[Dict]] = {"school": [], "hospital": [], "bus": []}
    walk_ways: List[tuple[int, List[int], Dict[str, str]]] = []
    drive_ways: List[tuple[int, List[int], Dict[str, str]]] = []
    walk_nodes: Dict[int, tuple[float, float]] = {}
    drive_nodes: Dict[int, tuple[float, float]] = {}

    fp = (
        osmium.FileProcessor(str(pbf_path))
        .with_locations("flex_mem")
        .with_filter(osmium.filter.EntityFilter(osmium.osm.NODE | osmium.osm.WAY))
        .with_filter(osmium.filter.KeyFilter("amenity", "healthcare", "highway", "public_transport"))
    )

    for obj in fp:
        if obj.is_node():
            if not obj.location.valid():
                continue
            lon, lat = obj.location.lon, obj.location.lat
            if not (minx <= lon <= maxx and miny <= lat <= maxy):
                continue
            cat = _classify_poi(obj.tags)
            if cat is not None:
                pt = Point(lon, lat)
                if buffer_poly.contains(pt):
                    pois[cat].append(_extract_poi_record(f"node/{obj.id}", obj.tags, cat, pt))

        elif obj.is_way():
            if len(obj.nodes) < 2:
                continue
            # Fast reject using first node before building full coordinate list
            first_nd = obj.nodes[0]
            if first_nd.location.valid():
                flon, flat = first_nd.location.lon, first_nd.location.lat
                if not (minx - 0.05 <= flon <= maxx + 0.05 and miny - 0.05 <= flat <= maxy + 0.05):
                    continue

            coords = []
            node_refs = []
            any_inside = False
            for nd in obj.nodes:
                if not nd.location.valid():
                    continue
                lon, lat = nd.location.lon, nd.location.lat
                coords.append((lon, lat))
                node_refs.append(nd.ref)
                if minx <= lon <= maxx and miny <= lat <= maxy:
                    any_inside = True

            if not any_inside or len(coords) < 2:
                continue

            # 1. Check POI (closed polygon campuses or platforms)
            cat = _classify_poi(obj.tags)
            if cat is not None:
                geom = Polygon(coords) if (len(coords) >= 4 and coords[0] == coords[-1]) else LineString(coords)
                rep_pt = geom.representative_point()
                if buffer_poly.contains(rep_pt):
                    pois[cat].append(_extract_poi_record(f"way/{obj.id}", obj.tags, cat, geom))

            # 2. Check Road Network
            hw = obj.tags.get("highway")
            if not hw or obj.tags.get("access", "") == "private":
                continue

            line = LineString(coords)
            if not line.intersects(buffer_poly):
                continue

            keep_tags = {
                k: obj.tags[k]
                for k in ("highway", "name", "oneway", "lanes", "maxspeed", "bridge", "tunnel", "junction", "service", "foot", "motor_vehicle")
                if k in obj.tags
            }

            if hw in WALK_HIGHWAYS and obj.tags.get("foot", "") != "no":
                walk_ways.append((obj.id, node_refs, keep_tags))
                for ref, (lon, lat) in zip(node_refs, coords):
                    walk_nodes[ref] = (lon, lat)

            if hw in DRIVE_HIGHWAYS and obj.tags.get("motor_vehicle", "") != "no":
                if hw == "service" and obj.tags.get("service", "") in ("parking_aisle", "driveway", "private"):
                    continue
                drive_ways.append((obj.id, node_refs, keep_tags))
                for ref, (lon, lat) in zip(node_refs, coords):
                    drive_nodes[ref] = (lon, lat)

    # Save POI layers
    for cat in ("school", "hospital", "bus"):
        records = pois[cat]
        gdf = (
            gpd.GeoDataFrame(records, crs=CRS_WGS84)
            if records
            else gpd.GeoDataFrame(
                columns=["osm_id", "name", "type_code", "sub_category", "operator", "address", "geometry"],
                crs=CRS_WGS84,
            )
        )
        out_path = RAW_DIR / f"poi_{cat}.geojson"
        gdf.to_file(out_path, driver="GeoJSON")
        logger.info("  -> Saved %d raw '%s' POIs to %s", len(gdf), cat, out_path.name)

    # Build OSMnx topological graphs from extracted local OSM XMLs
    for net_type, nodes_dict, ways_list, bidir in (
        ("walk", walk_nodes, walk_ways, True),
        ("drive", drive_nodes, drive_ways, False),
    ):
        xml_path = RAW_DIR / f"cau_giay_{net_type}.osm"
        _write_osm_xml(xml_path, nodes_dict, ways_list)
        logger.info("Building OSMnx '%s' graph from %s (%d ways, %d nodes)...", net_type, xml_path.name, len(ways_list), len(nodes_dict))
        G = ox.graph_from_xml(xml_path, bidirectional=bidir, simplify=True, retain_all=False)
        G = ox.truncate.largest_component(G, strongly=False)
        out_graphml = RAW_DIR / f"roads_{net_type}.graphml"
        ox.save_graphml(G, filepath=out_graphml)
        logger.info("  -> Saved '%s' graphml: %d nodes, %d edges", net_type, len(G.nodes), len(G.edges))
        xml_path.unlink(missing_ok=True)


def main() -> None:
    ensure_directories()
    district_gdf, wards_gdf = fetch_district_and_wards_osm_2026()
    district_gdf.to_file(RAW_DIR / "cau_giay_district.geojson", driver="GeoJSON")
    wards_gdf.to_file(RAW_DIR / "cau_giay_wards.geojson", driver="GeoJSON")

    # Build +2km edge-effect mitigation buffer
    district_m = district_gdf.to_crs(CRS_METRIC)
    buffered_wgs = gpd.GeoDataFrame(
        [{"name": f"Cau_Giay_Buffer_{EDGE_BUFFER_M}m", "geometry": district_m.geometry.buffer(EDGE_BUFFER_M).iloc[0]}],
        crs=CRS_METRIC,
    ).to_crs(CRS_WGS84)
    buffered_wgs.to_file(RAW_DIR / "cau_giay_buffer_2km.geojson", driver="GeoJSON")

    pbf_path = ensure_vietnam_pbf()
    extract_osm_local(pbf_path, buffered_wgs.geometry.iloc[0])
    logger.info("Step 1 (Data acquisition via OSM 2026 3-ward boundaries + Geofabrik PBF) completed successfully.")


if __name__ == "__main__":
    main()
