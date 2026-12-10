"""Step 5: Generate the academic Jupyter Notebook demo and a data-driven Capstone Report Draft
tailored to TS. Dao Nam Anh's Spatial Information Systems course (Electric Power University).
"""

from __future__ import annotations

import logging
from pathlib import Path

import geopandas as gpd
import nbformat as nbf
import pandas as pd

from src.config import (
    CRS_METRIC,
    FACILITY_SPECS,
    GPKG_PATH,
    LANDMARKS,
    MAPS_DIR,
    REPORT_DIR,
    ROOT_DIR,
    TABLES_DIR,
    ensure_directories,
)

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def build_demo_notebook() -> Path:
    """Create notebooks/01_demo_gis_analysis.ipynb mirroring course exercises (GeoPandas & Shapely)."""
    nb_dir = ROOT_DIR / "notebooks"
    nb_dir.mkdir(parents=True, exist_ok=True)
    nb_path = nb_dir / "01_demo_gis_analysis.ipynb"

    nb = nbf.v4.new_notebook()
    cells = [
        nbf.v4.new_markdown_cell(
            "# Chuyên đề Hệ thống Thông tin Không gian (GIS)\n"
            "## Đánh giá Tổng hợp Khả năng Tiếp cận Trường học, Bệnh viện & Trạm xe buýt tại Quận Cầu Giấy\n\n"
            "- **Môn học:** Hệ thống Thông tin Không gian — Trường Đại học Điện Lực (EPU)\n"
            "- **Nền tảng:** Python GIS (`geopandas`, `shapely`, `networkx`, `scipy`, `matplotlib`)\n"
            "- **Cơ sở dữ liệu:** OGC GeoPackage chuẩn hóa 3NF (`data/processed/cau_giay_gis.gpkg`)\n"
            "- **Hệ quy chiếu tính toán:** WGS 84 / UTM Zone 48N (`EPSG:32648`, đơn vị mét)"
        ),
        nbf.v4.new_code_cell(
            "import sqlite3\n"
            "import geopandas as gpd\n"
            "import pandas as pd\n"
            "from shapely.geometry import Point\n\n"
            "GPKG = '../data/processed/cau_giay_gis.gpkg'\n"
            "with sqlite3.connect(GPKG) as conn:\n"
            "    tables = pd.read_sql(\"SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'gpkg_%' AND name NOT LIKE 'rtree_%' AND name NOT LIKE 'sqlite_%'\", conn)\n"
            "print('Các bảng/lớp trong CSDL GeoPackage 3NF:')\n"
            "display(tables)"
        ),
        nbf.v4.new_markdown_cell(
            "### 1. Kiểm tra Hệ tọa độ (Chương 2) & Mô hình Dữ liệu Vector/Lưới (Chương 3–4)"
        ),
        nbf.v4.new_code_cell(
            "wards = gpd.read_file(GPKG, layer='wards')\n"
            "pois = gpd.read_file(GPKG, layer='poi_facilities')\n"
            "grid = gpd.read_file(GPKG, layer='accessibility_grid')\n"
            "ward_summary = gpd.read_file(GPKG, layer='ward_summary')\n\n"
            "print(f'Hệ quy chiếu tính toán: {wards.crs}')\n"
            "print(f'Tổng diện tích 3 phường khu vực Cầu Giấy: {wards.area_km2.sum():.3f} km²')\n"
            "print(f'Số ô lưới 100m x 100m: {len(grid)}')\n"
            "print('\\nThống kê số lượng POI (Nội quận vs Vùng đệm +2km chống hiệu ứng biên):')\n"
            "display(pd.crosstab(pois['type_code'], pois['in_cau_giay'], margins=True))"
        ),
        nbf.v4.new_markdown_cell(
            "### 2. Truy vấn Dữ liệu GIS 2 Chiều (Chương 5)\n"
            "- **Chiều 1 (Không gian → Thuộc tính):** Kiểm chứng tại cổng Trường Đại học Điện Lực (`21.0464, 105.7850`).\n"
            "- **Chiều 2 (Thuộc tính → Không gian):** Tìm tất cả ô lưới thuộc *vùng lõm tiếp cận* (`cai_balanced < 50`)."
        ),
        nbf.v4.new_code_cell(
            "# Chiều 1: Truy vấn không gian tại Trường ĐH Điện Lực (235 Hoàng Quốc Việt)\n"
            "epu_pt = gpd.GeoSeries([Point(105.7850, 21.0464)], crs='EPSG:4326').to_crs('EPSG:32648').iloc[0]\n"
            "epu_cell = grid[grid.contains(epu_pt)]\n"
            "if epu_cell.empty:\n"
            "    epu_cell = grid.loc[[grid.geometry.distance(epu_pt).idxmin()]]\n\n"
            "cols_show = [\n"
            "    'ward_name', 'cai_balanced', 'cai_student',\n"
            "    'nearest_school_name', 'dist_school_net_m',\n"
            "    'nearest_hospital_name', 'dist_hospital_net_m',\n"
            "    'nearest_bus_name', 'dist_bus_net_m'\n"
            "]\n"
            "print('Kết quả truy vấn không gian tại Trường Đại học Điện Lực:')\n"
            "display(epu_cell[cols_show].T)\n\n"
            "# Chiều 2: Truy vấn thuộc tính -> không gian (lọc ô lưới vùng lõm)\n"
            "underserved_cells = grid[grid['is_underserved'] == True]\n"
            "print(f'\\nSố ô lưới thuộc vùng lõm tiếp cận: {len(underserved_cells)} / {len(grid)} ({len(underserved_cells)/len(grid)*100:.1f}%)')"
        ),
        nbf.v4.new_markdown_cell(
            "### 3. Kết quả Xếp hạng 3 Phường mới & Đối chiếu Buffer vs Network Analysis (Chương 6)"
        ),
        nbf.v4.new_code_cell(
            "display(ward_summary.drop(columns=['geometry'])[\n"
            "    ['rank_accessibility', 'ward_name', 'area_km2', 'count_school', 'count_hospital', 'count_bus',\n"
            "     'mean_dist_school_net_m', 'mean_dist_hospital_net_m', 'mean_dist_bus_net_m',\n"
            "     'mean_cai_balanced', 'pct_area_underserved']\n"
            "])\n\n"
            "comp = pd.read_csv('../outputs/tables/buffer_vs_network_comparison.csv')\n"
            "print('\\nSo sánh diện tích bao phủ: Euclidean Buffer vs Network Isochrone:')\n"
            "display(comp)"
        ),
        nbf.v4.new_markdown_cell(
            "### 4. Hiển thị nhanh Bản đồ Chỉ số Tiếp cận Tổng hợp CAI (Chương 7)"
        ),
        nbf.v4.new_code_cell(
            "import matplotlib.pyplot as plt\n\n"
            "fig, ax = plt.subplots(figsize=(8, 8))\n"
            "grid.plot(column='cai_balanced', cmap='RdYlGn', vmin=15, vmax=100, legend=True, ax=ax)\n"
            "wards.boundary.plot(ax=ax, color='black', linewidth=1.0)\n"
            "ax.set_title('Chỉ số Tiếp cận Tổng hợp (CAI) — Quận Cầu Giấy (EPSG:32648)')\n"
            "plt.tight_layout()\n"
            "plt.show()"
        ),
    ]
    nb["cells"] = cells
    with open(nb_path, "w", encoding="utf-8") as f:
        nbf.write(nb, f)

    logger.info("Generated Jupyter Notebook: %s", nb_path)
    return nb_path


def _df_to_markdown(df: pd.DataFrame) -> str:
    """Render a DataFrame cleanly as a GitHub-flavored Markdown table without extra deps."""
    cols = list(df.columns)
    lines = [
        "| " + " | ".join(str(c) for c in cols) + " |",
        "| " + " | ".join("---" for _ in cols) + " |",
    ]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(str(row[c]) for c in cols) + " |")
    return "\n".join(lines)


def build_report_draft() -> Path:
    """Create report/bao_cao_chuyen_de_cau_giay.md populated with live computed results."""
    wards_m = gpd.read_file(GPKG_PATH, layer="wards")
    pois_m = gpd.read_file(GPKG_PATH, layer="poi_facilities")
    grid_m = gpd.read_file(GPKG_PATH, layer="accessibility_grid")
    ward_df = pd.read_csv(TABLES_DIR / "ward_accessibility_summary.csv")
    comp_df = pd.read_csv(TABLES_DIR / "buffer_vs_network_comparison.csv")
    uz_path = TABLES_DIR / "underserved_priority_zones.csv"
    uz_df = pd.read_csv(uz_path) if uz_path.exists() else pd.DataFrame()

    total_area = float(wards_m["area_km2"].sum())
    pois_in = pois_m[pois_m["in_cau_giay"]]
    pois_buf = pois_m[~pois_m["in_cau_giay"]]

    # Spot-check landmarks
    from shapely.geometry import Point

    lm_rows = []
    for lm in LANDMARKS:
        pt_m = gpd.GeoSeries([Point(lm["lon"], lm["lat"])], crs="EPSG:4326").to_crs(CRS_METRIC).iloc[0]
        hit = grid_m[grid_m.contains(pt_m)]
        if hit.empty:
            hit = grid_m.loc[[grid_m.geometry.distance(pt_m).idxmin()]]
        r = hit.iloc[0]
        lm_rows.append(
            {
                "Địa điểm khảo sát": lm["name"],
                "Phường": r["ward_name"],
                "CAI Cân bằng": f"{r['cai_balanced']:.1f}",
                "Trường gần nhất (m)": f"{r['nearest_school_name']} ({r['dist_school_net_m']:.0f}m)",
                "Y tế gần nhất (m)": f"{r['nearest_hospital_name']} ({r['dist_hospital_net_m']:.0f}m)",
                "Xe buýt gần nhất (m)": f"{r['nearest_bus_name']} ({r['dist_bus_net_m']:.0f}m)",
            }
        )
    lm_md = _df_to_markdown(pd.DataFrame(lm_rows))

    ward_table_md = _df_to_markdown(
        ward_df[
            [
                "rank_accessibility",
                "ward_name",
                "area_km2",
                "count_school",
                "count_hospital",
                "count_bus",
                "mean_dist_school_net_m",
                "mean_dist_hospital_net_m",
                "mean_dist_bus_net_m",
                "mean_cai_balanced",
                "pct_area_underserved",
            ]
        ].rename(
            columns={
                "rank_accessibility": "Hạng",
                "ward_name": "Phường",
                "area_km2": "DT (km²)",
                "count_school": "Trường",
                "count_hospital": "Y tế",
                "count_bus": "Buýt",
                "mean_dist_school_net_m": "TB Trường (m)",
                "mean_dist_hospital_net_m": "TB Y tế (m)",
                "mean_dist_bus_net_m": "TB Buýt (m)",
                "mean_cai_balanced": "CAI TB",
                "pct_area_underserved": "% Vùng lõm",
            }
        )
    )

    comp_table_md = _df_to_markdown(
        comp_df.rename(
            columns={
                "facility_type": "Nhóm tiện ích",
                "threshold_m": "Ngưỡng (m)",
                "buffer_area_km2": "DT Buffer (km²)",
                "buffer_pct": "% Buffer",
                "network_area_km2": "DT Mạng đường (km²)",
                "network_pct": "% Mạng đường",
                "overestimation_pct": "Buffer đánh giá quá cao (%)",
            }
        )
    )

    uz_md = (
        _df_to_markdown(
            uz_df.head(8)[["zone_id", "ward_name", "area_ha", "mean_cai", "main_deficit", "center_lat", "center_lon"]].rename(
                columns={
                    "zone_id": "Mã vùng",
                    "ward_name": "Phường",
                    "area_ha": "Diện tích (ha)",
                    "mean_cai": "CAI TB",
                    "main_deficit": "Thiếu hụt chính",
                    "center_lat": "Vĩ độ",
                    "center_lon": "Kinh độ",
                }
            )
        )
        if not uz_df.empty
        else "_Không phát hiện cụm vùng lõm lớn hơn 1,5 ha._"
    )

    top_ward = ward_df.iloc[0]
    bot_ward = ward_df.iloc[-1]

    report_text = f"""# BÁO CÁO CHUYÊN ĐỀ MÔN HỆ THỐNG THÔNG TIN KHÔNG GIAN (GIS)

**Đề tài:** Xây dựng Hệ thống GIS Đánh giá Tổng hợp Khả năng Tiếp cận Trường học, Bệnh viện và Trạm xe buýt tại Quận Cầu Giấy, Thành phố Hà Nội

**Học phần:** Hệ thống Thông tin Không gian — Giảng viên hướng dẫn: TS. Đào Nam Anh  
**Đơn vị:** Khoa Điện toán và Công nghệ số năng lượng — Trường Đại học Điện Lực (EPU)

---

## CHƯƠNG 1. TỔNG QUAN VÀ CƠ SỞ LÝ LUẬN

### 1.1. Tính cấp thiết của đề tài
Quận Cầu Giấy là một trong những quận đô thị hóa nhanh nhất phía Tây Hà Nội, tập trung mật độ dân số cao, nhiều trường đại học lớn (trong đó có Trường Đại học Điện Lực, ĐH Quốc gia Hà Nội, Học viện Báo chí & Tuyên truyền), các khu đô thị mới (Trung Hòa – Nhân Chính, Dịch Vọng, Yên Hòa) và các trục giao thông huyết mạch (Xuân Thủy – Cầu Giấy, Phạm Hùng, Trần Duy Hưng, Hoàng Quốc Việt). Việc đánh giá định lượng **khả năng tiếp cận đồng thời 3 nhóm tiện ích thiết yếu** (*Trường học – Bệnh viện/Y tế – Trạm xe buýt*) theo mô hình **"Đô thị 15 phút"** là cơ sở khoa học quan trọng hỗ trợ công tác quy hoạch hạ tầng xã hội và ra quyết định đầu tư công.

### 1.2. Mục tiêu và phạm vi nghiên cứu
- **Phạm vi không gian:** Toàn bộ khu vực Cầu Giấy theo **địa giới hành chính mới sau sắp xếp năm 2025** gồm **3 phường** (**Phường Cầu Giấy**, **Phường Nghĩa Đô**, **Phường Yên Hòa**) với tổng diện tích **{total_area:.3f} km²** (trong đó **Phường Nghĩa Đô** bao trọn trụ sở Trường Đại học Điện Lực tại 235 Hoàng Quốc Việt).
- **Xử lý Hiệu ứng biên (Edge Effect):** Dữ liệu mạng lưới đường bộ và điểm tiện ích được thu thập mở rộng thêm **vùng đệm +2.000 m** ra các quận lân cận (Ba Đình, Đống Đa, Thanh Xuân, Nam Từ Liêm, Bắc Từ Liêm) trước khi cắt kết quả theo ranh giới Cầu Giấy.
- **Mục tiêu hệ thống:** Xây dựng kiến trúc GIS 3 tầng gọn nhẹ gồm: (1) CSDL không gian chuẩn hóa 3NF định dạng OGC GeoPackage, (2) Động cơ phân tích không gian bằng Python (`geopandas`, `shapely`, `networkx`, `scipy`), và (3) Ứng dụng WebGIS tương tác hỗ trợ truy vấn 2 chiều.

---

## CHƯƠNG 2. KHU VỰC NGHIÊN CỨU, HỆ QUY CHIẾU VÀ NGUỒN DỮ LIỆU

### 2.1. Hệ quy chiếu và phép chiếu bản đồ (Liên hệ Chương 2 giáo trình)
- Dữ liệu thô từ GADM và OpenStreetMap sử dụng hệ tọa độ địa lý **WGS-84 (`EPSG:4326`, đơn vị độ)**.
- Trước khi thực hiện bất kỳ phép đo khoảng cách, diện tích, vùng đệm hay tìm đường nào, toàn bộ dữ liệu được chuyển đổi sang hệ tọa độ phẳng vuông góc **WGS 84 / UTM Zone 48N (`EPSG:32648`, đơn vị mét)** — tương thích trực tiếp với múi chiếu 48 tại khu vực Hà Nội (tham chiếu **VN-2000 / `EPSG:3405`**).

### 2.2. Nguồn dữ liệu và thống kê sau tiền xử lý
- **Ranh giới hành chính:** Trích xuất trực tiếp từ **OpenStreetMap (2026)** theo cấp hành chính mới sau sắp xếp năm 2025 (`admin_level=6`: Phường Cầu Giấy `rel/19335053`, Phường Nghĩa Đô `rel/19335054`, Phường Yên Hòa `rel/19335052`), đảm bảo đường biên bám sát chính xác tim các tuyến đường trục lớn (Phạm Văn Đồng, Phạm Hùng, Đường Láng, sông Tô Lịch).
- **Mạng lưới giao thông & Điểm tiện ích (POI):** Trích xuất trực tiếp từ gói dữ liệu mở chính thống **Geofabrik OpenStreetMap Việt Nam** bằng `osmium` + `osmnx`, khử trùng lặp bán kính 25–45m và chuyển đổi polygon khuôn viên sang điểm đại diện.

| Nhóm tiện ích | Nội quận Cầu Giấy | Vùng đệm (+2km) | Tổng đưa vào mô hình | Phương thức di chuyển |
| --- | ---: | ---: | ---: | --- |
| Trường học (`school`) | {int((pois_in['type_code']=='school').sum())} | {int((pois_buf['type_code']=='school').sum())} | {int((pois_m['type_code']=='school').sum())} | Đi bộ (~4,5 km/h) |
| Bệnh viện & Cơ sở y tế (`hospital`) | {int((pois_in['type_code']=='hospital').sum())} | {int((pois_buf['type_code']=='hospital').sum())} | {int((pois_m['type_code']=='hospital').sum())} | Xe máy/Ô tô (~21 km/h) |
| Trạm xe buýt (`bus`) | {int((pois_in['type_code']=='bus').sum())} | {int((pois_buf['type_code']=='bus').sum())} | {int((pois_m['type_code']=='bus').sum())} | Đi bộ (~4,5 km/h) |

![Bản đồ hiện trạng phân bố tiện ích quận Cầu Giấy](../outputs/maps/01_hien_trang_tien_ich_cau_giay.png)

---

## CHƯƠNG 3. KIẾN TRÚC HỆ THỐNG VÀ PHƯƠNG PHÁP NGHIÊN CỨU

### 3.1. Mô hình & Cấu trúc dữ liệu (Liên hệ Chương 3 & 4 giáo trình)
- **CSDL Quan hệ chuẩn hóa 3NF (`cau_giay_gis.gpkg`):** Tách bảng danh mục `facility_types` (khóa chính `type_code`), bảng ranh giới `wards` (`ward_id`), bảng thực thể `poi_facilities` (chứa khóa ngoại `type_code`, `ward_id`), lớp lưới phân tích `accessibility_grid` và bảng tổng hợp `ward_summary`.
- **Kết hợp 3 mô hình không gian:**
  1. **Vector Topology (Cung–Nút):** Đồ thị đường bộ `walk` (vô hướng) và `drive` (có hướng giữ đường một chiều) để chạy thuật toán **Multi-source Dijkstra**.
  2. **Đa giác Voronoi / Thiessen:** Phân hoạch không gian phục vụ gần nhất của từng điểm tiện ích (minh họa lý thuyết Chương 3B).
  3. **Lưới ô vuông đều `100m × 100m` ({len(grid_m)} ô lưới):** Tương đương mô hình Raster đa lớp giúp chồng lớp định lượng 3 tiêu chí thành chỉ số tổng hợp.

### 3.2. Công thức tính Chỉ số Tiếp cận Tổng hợp (CAI)
Khoảng cách mạng lưới thực tế $d_k$ (mét) từ tâm mỗi ô lưới tới tiện ích gần nhất nhóm $k$ được chuẩn hóa về thang điểm $[0, 100]$ bằng hàm suy giảm Gaussian:

$$S_k(d_k) = 100 \\cdot \\exp\\left(-\\frac{{d_k^2}}{{2\\sigma_k^2}}\\right)$$

Chỉ số Tiếp cận Tổng hợp **CAI (Composite Accessibility Index)** được tính bằng phép chồng lớp có trọng số:

$$\\text{{CAI}}_i = w_{{\\text{{school}}}} \\cdot S_{{\\text{{school}},i}} + w_{{\\text{{hospital}}}} \\cdot S_{{\\text{{hospital}},i}} + w_{{\\text{{bus}}}} \\cdot S_{{\\text{{bus}},i}}, \\quad \\sum w_k = 1$$

Hệ thống đánh giá đồng thời **4 kịch bản trọng số**: *Cân bằng* (35/35/30), *Gia đình có con nhỏ* (55/25/20), *Người cao tuổi* (10/55/35) và *Sinh viên* (15/25/60).

---

## CHƯƠNG 4. KẾT QUẢ PHÂN TÍCH VÀ THẢO LUẬN

### 4.1. So sánh phương pháp: Euclidean Buffer vs Network Analysis & Voronoi
Kết quả đối chiếu chứng minh rõ hạn chế của phương pháp vẽ vòng tròn Buffer đường chim bay truyền thống so với phân tích theo mạng lưới giao thông thực tế:

{comp_table_md}

![So sánh Buffer và Network Isochrone](../outputs/maps/02_so_sanh_buffer_vs_network.png)

![Đa giác Voronoi Thiessen](../outputs/maps/03_da_giac_voronoi_thiessen.png)

### 4.2. Đánh giá khả năng tiếp cận từng thành phần và Chỉ số Tổng hợp (CAI)
- **Phường có khả năng tiếp cận tốt nhất:** **{top_ward['ward_name']}** đạt **CAI = {top_ward['mean_cai_balanced']:.1f}/100** (tỉ lệ diện tích vùng lõm chỉ {top_ward['pct_area_underserved']:.1f}%).
- **Phường cần ưu tiên cải thiện nhất:** **{bot_ward['ward_name']}** có **CAI = {bot_ward['mean_cai_balanced']:.1f}/100** (tỉ lệ diện tích vùng lõm {bot_ward['pct_area_underserved']:.1f}%).

{ward_table_md}

![Điểm tiếp cận thành phần](../outputs/maps/04_diem_tiep_can_thanh_phan.png)

![Bản đồ chỉ số tổng hợp CAI và vùng lõm](../outputs/maps/05_chi_so_tong_hop_CAI_va_vung_lom.png)

![Biểu đồ xếp hạng 8 phường](../outputs/maps/06_bieu_do_so_sanh_8_phuong.png)

### 4.3. Kiểm chứng thực tế tại các địa điểm tiêu biểu (Spot-Check)
Kết quả truy vấn không gian trực tiếp trên hệ thống tại 6 địa điểm thực tế quen thuộc (bao gồm trụ sở **Trường Đại học Điện Lực**):

{lm_md}

### 4.4. Nhận diện Vùng lõm Tiếp cận ưu tiên quy hoạch
Các cụm khu vực có chỉ số `CAI < 50` hoặc thiếu đồng thời từ 2 tiện ích vượt chuẩn QCVN 01:2021/BXD trở lên:

{uz_md}

---

## CHƯƠNG 5. KẾT LUẬN, KIẾN NGHỊ VÀ HƯỚNG PHÁT TRIỂN

### 5.1. Kết luận chính
1. Hệ thống đã triển khai hoàn chỉnh chu trình GIS hiện đại trên nền tảng Python mã nguồn mở, kết hợp chặt chẽ lý thuyết 8 chương của môn học với dữ liệu thực tế quận Cầu Giấy.
2. Phân tích mạng lưới đường bộ cho thấy sự chênh lệch rõ rệt so với Buffer đường chim bay, phản ánh đúng tác động của mạng lưới ngõ phố và các rào cản không gian đô thị.
3. Mô hình tổng hợp 3 tiện ích trên lưới `100m × 100m` kết hợp WebGIS tương tác cho phép đánh giá linh hoạt theo từng nhóm đối tượng dân cư và định vị chính xác các cụm vùng lõm cần đầu tư bổ sung.

### 5.2. Kiến nghị & Hướng phát triển
- **Kiến nghị quy hoạch:** Bổ sung các tuyến xe buýt gom mini (*feeder bus*) vào sâu các cụm dân cư xa trục chính và tăng cường điểm trường/trạm y tế vệ tinh tại các vùng lõm thuộc nhóm phường có diện tích lớn và mật độ phát triển mới cao.
- **Hướng phát triển:** Tích hợp dữ liệu vận tốc giao thông theo thời gian thực (giờ cao điểm sáng/chiều), phân tích cung–cầu có trọng số quy mô giường bệnh/chỉ tiêu tuyển sinh (mô hình **E2SFCA**), và tích hợp tuyến đường sắt đô thị Nhổn – Ga Hà Nội.

---

## PHỤ LỤC: GỢI Ý KỊCH BẢN THUYẾT TRÌNH (30 PHÚT TRÊN LỚP / 15 PHÚT CUỐI KỲ)

| Phần trình bày | Thời lượng (30') | Thời lượng (15') | Nội dung trọng tâm |
| --- | :---: | :---: | --- |
| 1. Đặt vấn đề & Phạm vi Cầu Giấy | 4' | 2' | Vì sao chọn Cầu Giấy & mô hình tổng hợp 3 tiện ích ("Đô thị 15 phút") |
| 2. Kiến trúc 3 tầng & CSDL 3NF | 6' | 3' | Ánh xạ 8 chương môn học: EPSG:32648, GeoPackage 3NF, xử lý Hiệu ứng biên +2km |
| 3. Thuật toán & Đối chiếu phương pháp | 6' | 3' | Multi-source Dijkstra, Voronoi, Lưới 100m×100m, chứng minh Buffer đánh giá quá cao |
| 4. Demo trực tiếp WebGIS (React + MapLibre 3D) | 10' | 5' | Bật nền Vector 3D/Vệ tinh, đổi kịch bản trọng số (Sinh viên ĐH Điện Lực vs Người cao tuổi), click bản đồ vẽ lộ trình 3 tiện ích tại 235 Hoàng Quốc Việt |
| 5. Kết luận, Vùng lõm & Hỏi đáp | 4' | 2' | Bảng xếp hạng 3 phường mới, đề xuất tọa độ vùng lõm & trả lời câu hỏi giảng viên |
"""

    out_path = REPORT_DIR / "bao_cao_chuyen_de_cau_giay.md"
    out_path.write_text(report_text, encoding="utf-8")
    logger.info("Generated data-driven report draft: %s", out_path)
    return out_path


def main() -> None:
    ensure_directories()
    build_demo_notebook()
    build_report_draft()
    logger.info("Step 5 (Notebook & Report draft generation) completed successfully.")


if __name__ == "__main__":
    main()
