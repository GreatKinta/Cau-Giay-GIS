"""Run the entire Cau Giay GIS spatial accessibility pipeline end-to-end."""

from __future__ import annotations

import importlib
import logging
import time

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

STEPS = [
    ("Step 1: Fetch & Extract Spatial Data (GADM + OSM)", "src.01_fetch_osm_data"),
    ("Step 2: Preprocess & Build 3NF GeoPackage", "src.02_preprocess_gpkg"),
    ("Step 3: Spatial Accessibility Analysis (Buffer/Voronoi/Network/CAI)", "src.03_spatial_analysis"),
    ("Step 4: Export 300 DPI Thematic Cartographic Maps", "src.04_export_static_maps"),
    ("Step 5: Generate Jupyter Notebook & Capstone Report Draft", "src.05_generate_notebook_and_report"),
]


def main() -> None:
    t0 = time.time()
    for title, mod_name in STEPS:
        logger.info("=" * 68)
        logger.info("RUNNING %s", title)
        logger.info("=" * 68)
        s0 = time.time()
        mod = importlib.import_module(mod_name)
        mod.main()
        logger.info("Finished %s in %.1fs", mod_name, time.time() - s0)
    logger.info("ALL PIPELINE STEPS COMPLETED IN %.1fs.", time.time() - t0)


if __name__ == "__main__":
    main()
