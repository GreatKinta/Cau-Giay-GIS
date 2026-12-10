"""Central configuration for the Cau Giay Urban Accessibility GIS project."""

from pathlib import Path

# Project directories
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
OUTPUTS_DIR = ROOT_DIR / "outputs"
MAPS_DIR = OUTPUTS_DIR / "maps"
TABLES_DIR = OUTPUTS_DIR / "tables"
REPORT_DIR = ROOT_DIR / "report"

GPKG_PATH = PROCESSED_DIR / "cau_giay_gis.gpkg"

# Coordinate Reference Systems (Chapter 2)
CRS_WGS84 = "EPSG:4326"          # Geographic coordinates (lon, lat)
CRS_METRIC = "EPSG:32648"        # WGS 84 / UTM Zone 48N (meters - Hanoi)
CRS_VN2000 = "EPSG:3405"         # VN-2000 / UTM Zone 48N (reference)
CRS_WEB_MERCATOR = "EPSG:3857"   # Web tiles (Contextily / OSM basemap)

# Study Area: Cau Giay area — 3 post-2025 restructured wards (OSM 2026 official boundaries)
DISTRICT_QUERY = "Cầu Giấy – Nghĩa Đô – Yên Hòa, Hà Nội, Việt Nam"
DISTRICT_CENTER_LATLON = (21.0285, 105.7945)

EXPECTED_WARDS = [
    "Cầu Giấy",
    "Nghĩa Đô",
    "Yên Hòa",
]

# Official OpenStreetMap admin_level=6 relation IDs for the 3 restructured wards
OSM_NEW_WARD_REL_IDS = {
    "Cầu Giấy": 19335053,
    "Nghĩa Đô": 19335054,
    "Yên Hòa": 19335052,
}

# Approximate population reference for the 3 restructured wards (post-2025)
WARD_POPULATION_REF = {
    "Cầu Giấy": 96500,
    "Nghĩa Đô": 108400,
    "Yên Hòa": 102600,
}

# Spatial analysis parameters
EDGE_BUFFER_M = 2000             # +2 km buffer outside Cau Giay to eliminate Edge Effect
GRID_SIZE_M = 100                # 100m x 100m regular grid (Raster/Grid model)
POI_DEDUP_RADIUS_M = 30.0        # Deduplication threshold for clustered/duplicate OSM tags

# Travel speeds (meters per minute) for Hanoi inner-city conditions
WALK_SPEED_M_PER_MIN = 75.0      # ~4.5 km/h
DRIVE_SPEED_M_PER_MIN = 350.0    # ~21 km/h (urban motorbike/car average)

# Facility type metadata & QCVN 01:2021/BXD accessibility thresholds
FACILITY_SPECS = {
    "school": {
        "type_code": "school",
        "type_name": "Trường học",
        "travel_mode": "walk",
        "speed_m_per_min": WALK_SPEED_M_PER_MIN,
        "threshold_good_m": 500.0,     # <= 500m: Rất tốt (Tiểu học QCVN)
        "threshold_std_m": 1000.0,     # <= 1000m: Đạt chuẩn (THCS QCVN)
        "threshold_max_m": 1800.0,     # >= 1800m: Kém / Vùng lõm
        "sigma_m": 750.0,              # Gaussian decay scale
        "default_weight": 0.35,
        "color": "#2563EB",
    },
    "hospital": {
        "type_code": "hospital",
        "type_name": "Bệnh viện & Cơ sở y tế",
        "travel_mode": "drive",
        "speed_m_per_min": DRIVE_SPEED_M_PER_MIN,
        "threshold_good_m": 1000.0,    # <= 1000m (~3 phút xe máy)
        "threshold_std_m": 2000.0,     # <= 2000m (~6 phút xe máy)
        "threshold_max_m": 4000.0,     # >= 4000m (~12-15 phút)
        "sigma_m": 1600.0,             # Gaussian decay scale
        "default_weight": 0.35,
        "color": "#DC2626",
    },
    "bus": {
        "type_code": "bus",
        "type_name": "Trạm xe buýt",
        "travel_mode": "walk",
        "speed_m_per_min": WALK_SPEED_M_PER_MIN,
        "threshold_good_m": 300.0,     # <= 300m (~4 phút đi bộ)
        "threshold_std_m": 500.0,      # <= 500m (~7 phút đi bộ - chuẩn QCVN)
        "threshold_max_m": 1000.0,     # >= 1000m: Kém
        "sigma_m": 450.0,              # Gaussian decay scale
        "default_weight": 0.30,
        "color": "#059669",
    },
}

# 4 Demographic Weighting Scenarios for Composite Accessibility Index (CAI)
WEIGHT_SCENARIOS = {
    "balanced": {
        "label": "Cân bằng (Đô thị 15 phút)",
        "description": "Đánh giá tổng hợp cân bằng cả 3 nhóm tiện ích thiết yếu",
        "weights": {"school": 0.35, "hospital": 0.35, "bus": 0.30},
    },
    "young_family": {
        "label": "Hộ gia đình có con nhỏ",
        "description": "Ưu tiên khả năng tiếp cận trường học và cơ sở y tế",
        "weights": {"school": 0.55, "hospital": 0.25, "bus": 0.20},
    },
    "elderly": {
        "label": "Người cao tuổi",
        "description": "Ưu tiên bệnh viện/y tế gần nhà và giao thông công cộng",
        "weights": {"school": 0.10, "hospital": 0.55, "bus": 0.35},
    },
    "student": {
        "label": "Sinh viên (ĐH Điện Lực / ĐH Quốc gia)",
        "description": "Ưu tiên cao nhất cho mạng lưới trạm xe buýt đi học, đi làm",
        "weights": {"school": 0.15, "hospital": 0.25, "bus": 0.60},
    },
}

# Threshold defining an underserved cell ("vùng lõm tiếp cận")
UNDERSERVED_CAI_THRESHOLD = 50.0

# Landmark coordinates across the 3 restructured wards for manual/automated spot-check verification
LANDMARKS = [
    {"name": "Trường Đại học Điện Lực (235 Hoàng Quốc Việt)", "lat": 21.0464, "lon": 105.7850},
    {"name": "Bệnh viện E (Trần Cung)", "lat": 21.0507, "lon": 105.7897},
    {"name": "Công viên Nghĩa Đô (Nguyễn Văn Huyên)", "lat": 21.0405, "lon": 105.7955},
    {"name": "Công viên Cầu Giấy", "lat": 21.0280, "lon": 105.7902},
    {"name": "Điểm trung chuyển xe buýt Cầu Giấy", "lat": 21.0294, "lon": 105.8037},
    {"name": "Big C Thăng Long (Trần Duy Hưng)", "lat": 21.0073, "lon": 105.7931},
]


def ensure_directories() -> None:
    """Create all project directories if they do not exist."""
    for d in (RAW_DIR, PROCESSED_DIR, MAPS_DIR, TABLES_DIR, REPORT_DIR):
        d.mkdir(parents=True, exist_ok=True)
