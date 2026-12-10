# Hệ thống GIS Đánh giá Tổng hợp Khả năng Tiếp cận Tiện ích Đô thị — Quận Cầu Giấy (Hà Nội)

Đồ án chuyên đề học phần **Hệ thống Thông tin Không gian (GIS)** — Trường Đại học Điện Lực (EPU).  
Hệ thống đánh giá định lượng khả năng tiếp cận đồng thời **3 nhóm tiện ích thiết yếu** (*Trường học – Bệnh viện/Cơ sở y tế – Trạm xe buýt*) theo mô hình **"Đô thị 15 phút"** trên địa bàn **3 phường mới khu vực Cầu Giấy sau sắp xếp 2025** (*Cầu Giấy – Nghĩa Đô – Yên Hòa*, diện tích **12,463 km²**, có xử lý *Hiệu ứng biên* vùng đệm +2 km).

## Kiến trúc hệ thống (3 tầng hiện đại — GeoPackage 3NF + FastAPI GIS + React MapLibre GL JS 3D)

1. **Tầng Dữ liệu (`data/`):**
   - Ranh giới hành chính **3 phường mới khu vực Cầu Giấy** (*Cầu Giấy*, *Nghĩa Đô*, *Yên Hòa*) bám sát tim đường từ **OpenStreetMap (2026)**.
   - Mạng lưới đường bộ (`walk`, `drive`) và 3 lớp điểm tiện ích (POI) trích xuất từ **OpenStreetMap (Geofabrik Vietnam)**.
   - Lưu trữ chuẩn hóa **3NF** trong cơ sở dữ liệu địa lý **OGC GeoPackage** (`data/processed/cau_giay_gis.gpkg`, hệ tọa độ phẳng mét `EPSG:32648` — UTM Zone 48N).
2. **Tầng Phân tích Không gian & API (`src/`, `backend/`):**
   - Đối chiếu **Euclidean Buffer** (đường chim bay) vs **Đa giác Voronoi/Thiessen** vs **Phân tích mạng lưới đường bộ (Multi-source Dijkstra & Isochrone)**.
   - Chồng lớp đa tiêu chí trên lưới đều `100m × 100m` tính **Chỉ số Tiếp cận Tổng hợp (CAI, thang 0–100)** cho 4 kịch bản dân cư (*Cân bằng*, *Gia đình có con nhỏ*, *Người cao tuổi*, *Sinh viên*).
   - **FastAPI Backend (`backend/api.py`):** Phục vụ các lớp GeoJSON chuẩn WGS84, thống kê 8 phường và API tìm đường ngắn nhất trực tiếp (*Live Multi-modal Dijkstra*).
3. **Tầng WebGIS React & Sản phẩm Báo cáo (`frontend/`, `outputs/`, `notebooks/`, `report/`):**
   - **Ứng dụng WebGIS React + TypeScript + Tailwind CSS + MapLibre GL JS (`frontend/`):** Bản đồ Vector 3D 60 FPS sắc nét như Google Maps / VietMap / Goong (4 chế độ nền: *Chi tiết*, *3D Tòa nhà*, *GIS Sáng*, *Ảnh Vệ tinh*), thanh tìm kiếm tức thì, lọc theo phường, kéo thanh trượt trọng số cập nhật màu trực tiếp trên GPU, click bản đồ vẽ 3 tuyến đường thực tế và biểu đồ Recharts tương tác.
   - **Bộ 6 bản đồ chuyên đề 300 DPI** chuẩn bản đồ học tại `outputs/maps/`.
   - **Jupyter Notebook minh họa** (`notebooks/01_demo_gis_analysis.ipynb`) & **Bản thảo báo cáo 5 chương** (`report/bao_cao_chuyen_de_cau_giay.md`).

## Hướng dẫn chạy nhanh trên Windows (PowerShell)

```powershell
# 1. Khởi chạy WebGIS React + FastAPI (1 lệnh duy nhất, mở http://127.0.0.1:8000)
.\run_webgis.ps1

# 2. Chạy bộ kiểm thử tự động (8 test GIS + 5 test FastAPI)
.\.venv\Scripts\pytest.exe -v

# 3. (Tùy chọn) Chạy lại toàn bộ pipeline phân tích & xuất 6 bản đồ 300 DPI
.\.venv\Scripts\python.exe run_pipeline.py
```

## Cấu trúc thư mục

```text
GIS/
├── backend/
│   └── api.py                         # FastAPI Backend (GeoJSON API + Live Dijkstra + SPA server)
├── frontend/                          # Ứng dụng WebGIS React 18 + TypeScript + MapLibre GL JS 3D
│   ├── src/components/
│   │   ├── MapCanvas.tsx              # Bản đồ Vector 3D/Vệ tinh 60 FPS & 3 tuyến đường live
│   │   ├── SearchHeader.tsx           # Thanh tìm kiếm nổi & chip lọc kiểu Google Maps
│   │   ├── InspectorDrawer.tsx        # Panel tra cứu vị trí & thanh trượt trọng số GPU
│   │   └── AnalyticsModal.tsx         # Biểu đồ Recharts 8 phường, Buffer vs Network & Vùng lõm
│   └── dist/                          # Gói build production (phục vụ tự động qua FastAPI)
├── data/
│   ├── raw/                           # Dữ liệu nguồn GADM & OSM đã trích xuất cục bộ
│   └── processed/cau_giay_gis.gpkg    # CSDL không gian chuẩn hóa 3NF (EPSG:32648)
├── notebooks/
│   └── 01_demo_gis_analysis.ipynb     # Notebook minh họa GeoPandas/Shapely
├── outputs/
│   ├── maps/                          # 6 bản đồ & biểu đồ chuyên đề 300 DPI
│   └── tables/                        # Bảng thống kê CSV theo phường & đối chiếu phương pháp
├── report/
│   └── bao_cao_chuyen_de_cau_giay.md  # Bản thảo báo cáo 5 chương gắn số liệu thực tế
├── src/
│   ├── config.py                      # Tham số hệ tọa độ, ngưỡng QCVN & 4 kịch bản trọng số
│   ├── 01_fetch_osm_data.py           # Tải & trích xuất GADM + Geofabrik OSM PBF
│   ├── 02_preprocess_gpkg.py          # Chuẩn hóa EPSG:32648, khử trùng POI & tạo GeoPackage 3NF
│   ├── 03_spatial_analysis.py         # Lưới 100m, Buffer, Voronoi, Dijkstra Network & CAI
│   ├── 04_export_static_maps.py       # Xuất 6 bản đồ chuyên đề 300 DPI
│   └── 05_generate_notebook_and_report.py
├── tests/
│   ├── test_spatial_pipeline.py       # Kiểm thử toán học & toàn vẹn dữ liệu GIS
│   └── test_backend_api.py            # Kiểm thử tích hợp FastAPI & Live Routing
├── run_webgis.ps1                     # Khởi chạy nhanh WebGIS 1 lệnh
├── run_pipeline.py
└── requirements.txt
```
