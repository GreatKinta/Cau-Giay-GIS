"""Step 7: Generate a widescreen 16:9 Presentation Slide Deck PDF (12 slides)
using clean HTML5/CSS printed to vector PDF via Microsoft Edge Headless.

Output:
    report/Slide_Thuyet_Trinh_CauGiay_WebGIS_3D.pdf
"""

from __future__ import annotations

import base64
import logging
import subprocess
from pathlib import Path

import geopandas as gpd
import pandas as pd

from src.config import GPKG_PATH, MAPS_DIR, REPORT_DIR, TABLES_DIR, ensure_directories

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

EDGE_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
]


def _img_data_uri(path: Path) -> str:
    raw = path.read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _find_browser() -> Path:
    for p in EDGE_CANDIDATES:
        if p.exists():
            return p
    raise RuntimeError("Microsoft Edge or Chrome binary not found for PDF rendering.")


def build_slides_html() -> str:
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

    n_s_in = int((pois_in["type_code"] == "school").sum())
    n_h_in = int((pois_in["type_code"] == "hospital").sum())
    n_b_in = int((pois_in["type_code"] == "bus").sum())
    n_s_buf = int((pois_buf["type_code"] == "school").sum())
    n_h_buf = int((pois_buf["type_code"] == "hospital").sum())
    n_b_buf = int((pois_buf["type_code"] == "bus").sum())

    mean_d_s = float(grid_m["dist_school_net_m"].mean())
    mean_d_h = float(grid_m["dist_hospital_net_m"].mean())
    mean_d_b = float(grid_m["dist_bus_net_m"].mean())
    mean_sc_s = float(grid_m["score_school"].mean())
    mean_sc_h = float(grid_m["score_hospital"].mean())
    mean_sc_b = float(grid_m["score_bus"].mean())

    img_01 = _img_data_uri(MAPS_DIR / "01_hien_trang_tien_ich_cau_giay.png")
    img_02 = _img_data_uri(MAPS_DIR / "02_so_sanh_buffer_vs_network.png")
    img_03 = _img_data_uri(MAPS_DIR / "03_da_giac_voronoi_thiessen.png")
    img_04 = _img_data_uri(MAPS_DIR / "04_diem_tiep_can_thanh_phan.png")
    img_05 = _img_data_uri(MAPS_DIR / "05_chi_so_tong_hop_CAI_va_vung_lom.png")
    img_06 = _img_data_uri(MAPS_DIR / "06_bieu_do_so_sanh_8_phuong.png")

    ward_rows_html = ""
    for _, r in ward_df.iterrows():
        badge_cls = "bg-emerald" if r["rank_accessibility"] == 1 else ("bg-blue" if r["rank_accessibility"] == 2 else "bg-amber")
        ward_rows_html += f"""
        <tr>
          <td><span class="pill {badge_cls}">#{int(r['rank_accessibility'])}</span></td>
          <td><strong>Phường {r['ward_name']}</strong></td>
          <td class="num">{r['area_km2']:.2f} km²</td>
          <td class="num">{int(r['count_school'])} / {int(r['count_hospital'])} / {int(r['count_bus'])}</td>
          <td class="num">{r['mean_score_school']:.1f}</td>
          <td class="num">{r['mean_score_hospital']:.1f}</td>
          <td class="num">{r['mean_score_bus']:.1f}</td>
          <td class="num"><strong>{r['mean_cai_balanced']:.1f}</strong></td>
          <td class="num text-red">{r['pct_area_underserved']:.1f}%</td>
        </tr>"""

    comp_rows_html = ""
    for _, r in comp_df.iterrows():
        comp_rows_html += f"""
        <tr>
          <td><strong>{r['facility_type']}</strong></td>
          <td class="num">{int(r['threshold_m'])} m</td>
          <td class="num">{r['buffer_pct']}%</td>
          <td class="num text-green"><strong>{r['network_pct']}%</strong></td>
          <td class="num text-red"><strong>+{r['overestimation_pct']}%</strong></td>
        </tr>"""

    uz_rows_html = ""
    if not uz_df.empty:
        for _, z in uz_df.iterrows():
            uz_rows_html += f"""
            <tr>
              <td><span class="pill bg-red">{z['zone_id']}</span></td>
              <td><strong>Phường {z['ward_name']}</strong></td>
              <td class="num">{z['area_ha']:.2f} ha</td>
              <td class="num text-red"><strong>{z['mean_cai']:.1f}</strong></td>
              <td>{z['main_deficit']}</td>
              <td class="mono">{z['center_lat']:.4f}, {z['center_lon']:.4f}</td>
            </tr>"""
    else:
        uz_rows_html = "<tr><td colspan='6'>Không phát hiện cụm vùng lõm lớn hơn 1,5 ha.</td></tr>"

    html = f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<title>Slide Thuyết trình — Hệ thống WebGIS 3D Khu vực Cầu Giấy</title>
<style>
  @page {{
    size: 13.333in 7.5in;
    margin: 0;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: 'Segoe UI', Arial, sans-serif;
    color: #0f172a;
    background: #ffffff;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}
  .slide {{
    width: 13.333in;
    height: 7.5in;
    position: relative;
    overflow: hidden;
    page-break-after: always;
    display: flex;
    flex-direction: column;
    background: #f8fafc;
    padding: 0.42in 0.52in 0.44in 0.52in;
  }}
  .slide:last-child {{ page-break-after: auto; }}

  /* Cover & Closing dark slides */
  .slide-dark {{
    background: linear-gradient(135deg, #0b132b 0%, #15264f 52%, #1d4ed8 100%);
    color: #ffffff;
    justify-content: space-between;
    padding: 0.55in 0.72in;
  }}
  .cover-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-bottom: 1px solid rgba(255,255,255,0.22);
    padding-bottom: 14px;
    font-size: 14px;
    letter-spacing: 0.04em;
    color: #cbd5e1;
  }}
  .cover-main {{
    margin: auto 0;
    max-width: 10.8in;
  }}
  .cover-kicker {{
    display: inline-block;
    background: rgba(59,130,246,0.28);
    border: 1px solid rgba(147,197,253,0.45);
    color: #dbeafe;
    padding: 6px 16px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    margin-bottom: 18px;
  }}
  .cover-title {{
    font-size: 38px;
    line-height: 1.2;
    font-weight: 800;
    margin-bottom: 18px;
    color: #ffffff;
  }}
  .cover-sub {{
    font-size: 18px;
    line-height: 1.5;
    color: #dbeafe;
    max-width: 9.8in;
    margin-bottom: 26px;
  }}
  .badge-row {{ display: flex; flex-wrap: wrap; gap: 10px; }}
  .tech-badge {{
    background: rgba(255,255,255,0.12);
    border: 1px solid rgba(255,255,255,0.24);
    color: #f8fafc;
    padding: 7px 14px;
    border-radius: 10px;
    font-size: 13px;
    font-weight: 600;
  }}
  .cover-footer {{
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    border-top: 1px solid rgba(255,255,255,0.2);
    padding-top: 16px;
    font-size: 14px;
    color: #cbd5e1;
  }}

  /* Standard slide header & footer */
  .s-header {{
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    border-bottom: 2.5px solid #1d4ed8;
    padding-bottom: 10px;
    margin-bottom: 18px;
  }}
  .s-kicker {{
    font-size: 11.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #2563eb;
    margin-bottom: 3px;
  }}
  .s-title {{
    font-size: 24px;
    font-weight: 800;
    color: #0f172a;
    line-height: 1.18;
  }}
  .s-num {{
    font-size: 13px;
    font-weight: 700;
    color: #64748b;
    background: #e2e8f0;
    padding: 4px 12px;
    border-radius: 999px;
  }}
  .s-body {{
    flex: 1;
    display: flex;
    flex-direction: column;
    min-height: 0;
  }}
  .s-footer {{
    margin-top: 10px;
    padding-top: 8px;
    border-top: 1px solid #e2e8f0;
    display: flex;
    justify-content: space-between;
    font-size: 11px;
    color: #64748b;
  }}

  /* Layout helpers */
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; flex: 1; min-height: 0; }}
  .grid-2-asym {{ display: grid; grid-template-columns: 1.05fr 0.95fr; gap: 22px; flex: 1; min-height: 0; }}
  .grid-2-map {{ display: grid; grid-template-columns: 0.95fr 1.05fr; gap: 22px; flex: 1; min-height: 0; }}
  .grid-3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }}
  .grid-4 {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }}

  .card {{
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    padding: 15px 18px;
    box-shadow: 0 2px 8px rgba(15,23,42,0.05);
  }}
  .card-blue {{ background: #eff6ff; border-color: #bfdbfe; }}
  .card-green {{ background: #ecfdf5; border-color: #a7f3d0; }}
  .card-red {{ background: #fef2f2; border-color: #fecaca; }}
  .card-dark {{ background: #0f172a; color: #f8fafc; border-color: #1e293b; }}

  .card h3 {{ font-size: 15px; font-weight: 700; color: #0f172a; margin-bottom: 8px; }}
  .card-dark h3 {{ color: #93c5fd; }}
  .card p, .card li {{ font-size: 13px; line-height: 1.48; color: #334155; }}
  .card-dark p, .card-dark li {{ color: #e2e8f0; }}
  ul {{ padding-left: 18px; }}
  li {{ margin-bottom: 5px; }}

  .kpi-val {{ font-size: 28px; font-weight: 800; line-height: 1.1; }}
  .kpi-lbl {{ font-size: 12px; font-weight: 600; color: #475569; margin-top: 4px; }}

  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 12.5px;
    background: #ffffff;
    border-radius: 10px;
    overflow: hidden;
    border: 1px solid #e2e8f0;
  }}
  th {{
    background: #0f172a;
    color: #ffffff;
    text-align: left;
    padding: 8px 10px;
    font-weight: 700;
    font-size: 11.5px;
  }}
  td {{
    padding: 7px 10px;
    border-bottom: 1px solid #e2e8f0;
    color: #1e293b;
  }}
  tr:nth-child(even) td {{ background: #f8fafc; }}
  .num {{ text-align: right; }}
  .mono {{ font-family: Consolas, monospace; font-size: 11.5px; }}
  .text-red {{ color: #b91c1c; }}
  .text-green {{ color: #047857; }}
  .text-blue {{ color: #1d4ed8; }}

  .pill {{
    display: inline-block;
    padding: 2px 9px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 700;
    color: #ffffff;
  }}
  .bg-emerald {{ background: #059669; }}
  .bg-blue {{ background: #2563eb; }}
  .bg-amber {{ background: #d97706; }}
  .bg-red {{ background: #dc2626; }}

  .img-box {{
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    padding: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    min-height: 0;
  }}
  .img-box img {{
    max-width: 100%;
    max-height: 100%;
    object-fit: contain;
    border-radius: 8px;
  }}
  .formula-box {{
    background: #0f172a;
    color: #f8fafc;
    border-radius: 12px;
    padding: 12px 16px;
    font-family: Consolas, 'Segoe UI', monospace;
    font-size: 14px;
    line-height: 1.6;
    margin: 8px 0;
  }}
</style>
</head>
<body>

<!-- ==================== SLIDE 1: COVER ==================== -->
<section class="slide slide-dark">
  <div class="cover-top">
    <div><strong>TRƯỜNG ĐẠI HỌC ĐIỆN LỰC</strong> — KHOA ĐIỆN TOÁN & CÔNG NGHỆ SỐ NĂNG LƯỢNG</div>
    <div>HỌC PHẦN: HỆ THỐNG THÔNG TIN KHÔNG GIAN (GIS)</div>
  </div>
  <div class="cover-main">
    <div class="cover-kicker">Báo cáo Chuyên đề Cuối kỳ • Đô thị 15 Phút</div>
    <h1 class="cover-title">Xây dựng Hệ thống WebGIS 3D Đánh giá Tổng hợp Khả năng Tiếp cận Trường học, Bệnh viện & Trạm xe buýt</h1>
    <p class="cover-sub">
      Nghiên cứu thực nghiệm tại <strong>khu vực Cầu Giấy (Hà Nội)</strong> theo địa giới hành chính mới năm 2025–2026
      gồm <strong>3 phường: Cầu Giấy – Nghĩa Đô – Yên Hòa</strong> ({total_area:.3f} km²).
    </p>
    <div class="badge-row">
      <span class="tech-badge">Python GIS (GeoPandas / Shapely / NetworkX)</span>
      <span class="tech-badge">OGC GeoPackage 3NF (EPSG:32648)</span>
      <span class="tech-badge">Multi-source Dijkstra & CAI</span>
      <span class="tech-badge">FastAPI + React + MapLibre GL JS 3D</span>
    </div>
  </div>
  <div class="cover-footer">
    <div>Giảng viên hướng dẫn: <strong>TS. Đào Nam Anh</strong></div>
    <div>Trường ĐH Điện Lực — 235 Hoàng Quốc Việt, Phường Nghĩa Đô, Hà Nội</div>
  </div>
</section>

<!-- ==================== SLIDE 2: PROBLEM & STUDY AREA ==================== -->
<section class="slide">
  <div class="s-header">
    <div>
      <div class="s-kicker">01 • Đặt vấn đề & Phạm vi nghiên cứu</div>
      <div class="s-title">Bài toán "Đô thị 15 Phút" tại Khu vực 3 Phường mới Cầu Giấy</div>
    </div>
    <div class="s-num">02 / 12</div>
  </div>
  <div class="s-body grid-2-asym">
    <div style="display:flex; flex-direction:column; gap:12px;">
      <div class="card card-blue">
        <h3>Tại sao đánh giá đồng thời cả 3 tiện ích?</h3>
        <p>Chất lượng sống đô thị không phụ thuộc đơn lẻ vào một hạ tầng mà là sự cộng hưởng giữa <strong>Giáo dục (Trường học)</strong>, <strong>Y tế (Bệnh viện/Phòng khám)</strong> và <strong>Giao thông công cộng (Trạm xe buýt)</strong>.</p>
      </div>
      <div class="card">
        <h3>Phạm vi địa lý cập nhật 2025–2026 (OSM)</h3>
        <ul>
          <li>Tổng diện tích: <strong>{total_area:.3f} km²</strong> gồm 3 phường mới: <strong>Yên Hòa</strong> (4,13 km²), <strong>Cầu Giấy</strong> (3,93 km²) và <strong>Nghĩa Đô</strong> (4,40 km²).</li>
          <li>Đường biên bám sát tim các trục lớn (Phạm Văn Đồng, Phạm Hùng, Đường Láng, sông Tô Lịch).</li>
          <li><strong>Trường ĐH Điện Lực (235 Hoàng Quốc Việt)</strong> nằm trực tiếp trong <strong>Phường Nghĩa Đô mới</strong> — thuận lợi kiểm chứng thực địa.</li>
        </ul>
      </div>
      <div class="grid-3">
        <div class="card card-blue" style="text-align:center;">
          <div class="kpi-val text-blue">{n_s_in}</div>
          <div class="kpi-lbl">Trường học nội vùng</div>
        </div>
        <div class="card card-red" style="text-align:center;">
          <div class="kpi-val text-red">{n_h_in}</div>
          <div class="kpi-lbl">Cơ sở Y tế nội vùng</div>
        </div>
        <div class="card card-green" style="text-align:center;">
          <div class="kpi-val text-green">{n_b_in}</div>
          <div class="kpi-lbl">Trạm xe buýt nội vùng</div>
        </div>
      </div>
    </div>
    <div class="img-box">
      <img src="{img_01}" alt="Hiện trạng tiện ích" />
    </div>
  </div>
  <div class="s-footer">
    <span>Hệ thống Thông tin Không gian — ĐH Điện Lực</span>
    <span>Nguồn dữ liệu: OpenStreetMap 2026 & Geofabrik Vietnam</span>
  </div>
</section>

<!-- ==================== SLIDE 3: 3-TIER ARCHITECTURE & COURSE MAPPING ==================== -->
<section class="slide">
  <div class="s-header">
    <div>
      <div class="s-kicker">02 • Thiết kế Hệ thống</div>
      <div class="s-title">Kiến trúc WebGIS 3 Tầng & Ánh xạ Trực tiếp 8 Chương Giáo trình</div>
    </div>
    <div class="s-num">03 / 12</div>
  </div>
  <div class="s-body" style="gap:14px;">
    <!-- 3-Tier Visual Cards -->
    <div class="grid-3">
      <div class="card card-blue">
        <h3>Tầng 1: Dữ liệu & CSDL 3NF</h3>
        <ul>
          <li>Trích xuất PBF bằng bộ lọc C++ <strong>Osmium</strong>.</li>
          <li>Mở rộng vùng đệm <strong>+2 km</strong> chống Hiệu ứng biên.</li>
          <li>Chiếu phẳng <strong>UTM 48N (EPSG:32648)</strong>.</li>
          <li>Lưu chuẩn hóa 3NF trong <strong>cau_giay_gis.gpkg</strong> (R-Tree Index).</li>
        </ul>
      </div>
      <div class="card card-green">
        <h3>Tầng 2: Động cơ GIS & FastAPI</h3>
        <ul>
          <li>2 đồ thị Topology: <strong>walk</strong> (31,7k nút) & <strong>drive</strong> (20,6k nút).</li>
          <li><strong>Multi-source Dijkstra</strong> + Voronoi + Buffer.</li>
          <li>Lưới <strong>100m × 100m</strong> (1.367 ô) tính chỉ số CAI.</li>
          <li><strong>FastAPI</strong> nén GZip + API định tuyến live.</li>
        </ul>
      </div>
      <div class="card" style="background:#f5f3ff; border-color:#ddd6fe;">
        <h3>Tầng 3: WebGIS React 3D & Báo cáo</h3>
        <ul>
          <li><strong>React 18 + TypeScript + MapLibre GL JS</strong>.</li>
          <li>4 nền Vector/3D/Vệ tinh miễn phí 60 FPS.</li>
          <li>Truy vấn 2 chiều & Sliders trọng số GPU.</li>
          <li>Xuất <strong>6 bản đồ 300 DPI</strong> + Notebook + 13 pytest.</li>
        </ul>
      </div>
    </div>

    <!-- 8-Chapter Mapping Table -->
    <table>
      <thead>
        <tr>
          <th style="width:22%;">Chương giáo trình</th>
          <th style="width:28%;">Lý thuyết trọng tâm</th>
          <th style="width:50%;">Hiện thực hóa trong dự án Cầu Giấy WebGIS</th>
        </tr>
      </thead>
      <tbody>
        <tr><td><strong>Chương 1 & 2</strong></td><td>Chu trình GIS & Hệ tọa độ UTM / VN-2000</td><td>Chuyển đổi WGS-84 (EPSG:4326) → UTM 48N (EPSG:32648) trước mọi phép đo diện tích & khoảng cách</td></tr>
        <tr><td><strong>Chương 3 & 4</strong></td><td>Vector Topology, Voronoi, Raster & 3NF</td><td>Đồ thị cung–nút, 319 đa giác Voronoi, lưới 100m×100m (1.367 ô), CSDL GeoPackage chuẩn hóa 3NF</td></tr>
        <tr><td><strong>Chương 5</strong></td><td>Truy vấn Không gian ↔ Thuộc tính</td><td>Click bản đồ vẽ 3 lộ trình Dijkstra thực tế; tìm kiếm tiếng Việt, lọc phường & lọc ngưỡng điểm</td></tr>
        <tr><td><strong>Chương 6, 7 & 8</strong></td><td>Phân tích mạng lưới, Chồng lớp & Hiển thị</td><td>Đối chiếu Buffer vs Network Isochrone, chồng lớp CAI 4 kịch bản, 6 bản đồ 300 DPI & WebGIS 3D</td></tr>
      </tbody>
    </table>
  </div>
  <div class="s-footer">
    <span>Hệ thống Thông tin Không gian — ĐH Điện Lực</span>
    <span>Kiến trúc 3 tầng gọn nhẹ — Triển khai bảo vệ chỉ bằng 1 lệnh duy nhất</span>
  </div>
</section>

<!-- ==================== SLIDE 4: DATA, CRS & 3NF SCHEMA ==================== -->
<section class="slide">
  <div class="s-header">
    <div>
      <div class="s-kicker">03 • Cơ sở dữ liệu & Tiền xử lý</div>
      <div class="s-title">Chuẩn hóa Hệ tọa độ, Xử lý Hiệu ứng biên (+2 km) & Lược đồ 3NF</div>
    </div>
    <div class="s-num">04 / 12</div>
  </div>
  <div class="s-body grid-2">
    <div style="display:flex; flex-direction:column; gap:12px;">
      <div class="card">
        <h3>Thống kê Dữ liệu sau Tiền xử lý & Khử trùng lặp (cKDTree)</h3>
        <table style="margin-top:6px;">
          <thead>
            <tr>
              <th>Nhóm tiện ích</th>
              <th class="num">Nội vùng</th>
              <th class="num">Vùng đệm +2km</th>
              <th class="num">Tổng mô hình</th>
            </tr>
          </thead>
          <tbody>
            <tr><td><strong>Trường học</strong> (walk)</td><td class="num">{n_s_in}</td><td class="num">{n_s_buf}</td><td class="num"><strong>{n_s_in + n_s_buf}</strong></td></tr>
            <tr><td><strong>Bệnh viện & Y tế</strong> (drive)</td><td class="num">{n_h_in}</td><td class="num">{n_h_buf}</td><td class="num"><strong>{n_h_in + n_h_buf}</strong></td></tr>
            <tr><td><strong>Trạm xe buýt</strong> (walk)</td><td class="num">{n_b_in}</td><td class="num">{n_b_buf}</td><td class="num"><strong>{n_b_in + n_b_buf}</strong></td></tr>
          </tbody>
        </table>
      </div>
      <div class="card card-blue">
        <h3>Vì sao bắt buộc mở rộng vùng đệm +2.000 m?</h3>
        <p>Người dân sát trục Phạm Văn Đồng, Phạm Hùng, Đường Láng vẫn sử dụng trường học, bệnh viện, trạm buýt nằm ngay bên kia ranh giới phường. Nếu cắt cụt dữ liệu theo biên hành chính, khu vực rìa sẽ bị đánh giá sai thành "vùng lõm giả".</p>
      </div>
    </div>
    <div class="card">
      <h3>Thiết kế CSDL Quan hệ Không gian Chuẩn 3NF (cau_giay_gis.gpkg)</h3>
      <ul style="margin-top:8px;">
        <li><strong>wards</strong> (<code>ward_id PK</code>, <code>ward_name</code>, <code>area_km2</code>, <code>population_est</code>, <code>geom_polygon</code>)</li>
        <li><strong>facility_types</strong> (<code>type_code PK</code>, <code>travel_mode</code>, <code>threshold_good_m</code>, <code>threshold_std_m</code>, <code>sigma_m</code>) — tách riêng ngưỡng QCVN tránh lặp dữ liệu.</li>
        <li><strong>poi_facilities</strong> (<code>poi_id PK</code>, <code>type_code FK</code>, <code>ward_id FK</code>, <code>in_cau_giay</code>, <code>name</code>, <code>geom_point</code>).</li>
        <li><strong>road_walk_nodes / edges & road_drive_nodes / edges</strong> — lưu trọn vẹn mô hình Topology cung–nút (arc–node).</li>
        <li><strong>accessibility_grid</strong> (1.367 ô 100m×100m: khoảng cách mạng đường, điểm thành phần 0–100, CAI 4 kịch bản).</li>
        <li><strong>ward_summary, voronoi_zones, service_buffers, service_isochrones, underserved_zones</strong>.</li>
      </ul>
    </div>
  </div>
  <div class="s-footer">
    <span>Hệ quy chiếu chuẩn: WGS 84 / UTM Zone 48N (EPSG:32648 — đơn vị mét)</span>
    <span>Toàn vẹn dữ liệu được xác minh tự động bằng pytest</span>
  </div>
</section>

<!-- ==================== SLIDE 5: NETWORK ALGORITHM & CAI MODEL ==================== -->
<section class="slide">
  <div class="s-header">
    <div>
      <div class="s-kicker">04 • Phương pháp Phân tích Không gian</div>
      <div class="s-title">Multi-source Dijkstra Đa phương thức & Mô hình Chồng lớp Tổng hợp CAI</div>
    </div>
    <div class="s-num">05 / 12</div>
  </div>
  <div class="s-body grid-2">
    <div style="display:flex; flex-direction:column; gap:12px;">
      <div class="card">
        <h3>1. Định tuyến Mạng lưới Thực tế (Network Analysis)</h3>
        <ul>
          <li><strong>Trường học & Trạm buýt (walk):</strong> Đồ thị vô hướng (31.750 nút, 87.514 cạnh), vận tốc đi bộ 4,5 km/h. Chuẩn QCVN 01:2021/BXD: Buýt ≤ 500 m, Trường ≤ 1.000 m.</li>
          <li><strong>Bệnh viện & Y tế (drive):</strong> Đồ thị có hướng giữ nguyên đường một chiều (20.621 nút, 47.469 cạnh), vận tốc đô thị 21 km/h. Chạy Multi-source Dijkstra trên đồ thị đảo chiều <code>G.reverse()</code> để tìm đúng chiều đi từ nhà tới bệnh viện.</li>
          <li>Cộng khoảng cách snap vào/ra nút đường đảm bảo bất đẳng thức toán học <strong>d<sub>network</sub> ≥ d<sub>euclidean</sub></strong> trên 100% ô lưới.</li>
        </ul>
      </div>
      <div class="card card-dark">
        <h3>2. Hàm suy giảm Gaussian & Chỉ số Tổng hợp CAI</h3>
        <div class="formula-box" style="background:rgba(255,255,255,0.08); margin-top:6px;">
          S<sub>k</sub>(d<sub>k</sub>) = 100 · exp( − d<sub>k</sub>² / (2 · σ<sub>k</sub>²) )  ∈ [0, 100]<br/>
          CAI<sub>i</sub> = w<sub>school</sub>·S<sub>school,i</sub> + w<sub>hospital</sub>·S<sub>hospital,i</sub> + w<sub>bus</sub>·S<sub>bus,i</sub>
        </div>
      </div>
    </div>

    <div style="display:flex; flex-direction:column; gap:10px;">
      <div class="card">
        <h3>3. Bốn Kịch bản Trọng số theo Nhóm Đối tượng Dân cư</h3>
        <p style="margin-bottom:10px;">Thay vì áp một bộ trọng số cứng, hệ thống cho phép đánh giá độ nhạy và chỉnh trọng số thời gian thực trên WebGIS:</p>
        <div style="display:flex; flex-direction:column; gap:8px;">
          <div class="card card-blue" style="padding:10px 14px;">
            <div style="display:flex; justify-content:space-between;"><strong>1. Cân bằng (Đô thị 15 phút)</strong><span class="pill bg-blue">35% / 35% / 30%</span></div>
            <p style="font-size:12px;">Đánh giá tổng thể cân bằng cả Giáo dục, Y tế và Xe buýt.</p>
          </div>
          <div class="card" style="padding:10px 14px;">
            <div style="display:flex; justify-content:space-between;"><strong>2. Hộ gia đình có con nhỏ</strong><span class="pill bg-blue">55% / 25% / 20%</span></div>
            <p style="font-size:12px;">Ưu tiên cao nhất cho khoảng cách đi bộ tới Trường học.</p>
          </div>
          <div class="card card-red" style="padding:10px 14px;">
            <div style="display:flex; justify-content:space-between;"><strong>3. Người cao tuổi</strong><span class="pill bg-red">10% / 55% / 35%</span></div>
            <p style="font-size:12px;">Ưu tiên tiếp cận Bệnh viện/Cơ sở y tế và Trạm xe buýt.</p>
          </div>
          <div class="card card-green" style="padding:10px 14px;">
            <div style="display:flex; justify-content:space-between;"><strong>4. Sinh viên (ĐH Điện Lực / ĐHQG)</strong><span class="pill bg-emerald">15% / 25% / 60%</span></div>
            <p style="font-size:12px;">Ưu tiên mật độ và khoảng cách đi bộ tới Trạm xe buýt.</p>
          </div>
        </div>
      </div>
    </div>
  </div>
  <div class="s-footer">
    <span>Tiêu chuẩn tham chiếu: Quy chuẩn Kỹ thuật Quốc gia QCVN 01:2021/BXD</span>
    <span>Multi-source Dijkstra (NetworkX) + Weighted Grid Overlay</span>
  </div>
</section>

<!-- ==================== SLIDE 6: BUFFER VS NETWORK ==================== -->
<section class="slide">
  <div class="s-header">
    <div>
      <div class="s-kicker">05 • Kết quả Đối chiếu Phương pháp</div>
      <div class="s-title">Chứng minh Sự vượt trội của Phân tích Mạng lưới so với Buffer Truyền thống</div>
    </div>
    <div class="s-num">06 / 12</div>
  </div>
  <div class="s-body" style="gap:12px;">
    <div class="img-box" style="flex:1.15;">
      <img src="{img_02}" alt="Buffer vs Network" />
    </div>
    <div class="grid-2" style="flex:0.85;">
      <table>
        <thead>
          <tr>
            <th>Nhóm tiện ích</th>
            <th class="num">Ngưỡng</th>
            <th class="num">% Buffer</th>
            <th class="num">% Mạng đường</th>
            <th class="num">Quá cao</th>
          </tr>
        </thead>
        <tbody>{comp_rows_html}</tbody>
      </table>
      <div class="card card-red">
        <h3>Phát hiện định lượng quan trọng</h3>
        <ul>
          <li>Khoảng cách đi thực tế trên mạng lưới đường phố Cầu Giấy dài gấp <strong>~1,85 lần</strong> khoảng cách đường chim bay (<em>hệ số uốn khúc đô thị</em>).</li>
          <li>Phương pháp <strong>Euclidean Buffer</strong> bỏ qua ngõ cụt, đường một chiều và các rào cản (Vành đai 3 trên cao, sông Tô Lịch, khuôn viên đóng) nên liên tục <strong>đánh giá quá cao</strong> độ bao phủ thực tế.</li>
          <li><strong>Network Isochrone</strong> phản ánh chính xác các khe hở phục vụ ẩn sâu trong khu dân cư.</li>
        </ul>
      </div>
    </div>
  </div>
  <div class="s-footer">
    <span>Liên hệ Chương 3 (Topology) & Chương 6 (Phân tích mạng lưới)</span>
    <span>Độ bao phủ tính trên diện tích thực tế {total_area:.3f} km²</span>
  </div>
</section>

<!-- ==================== SLIDE 7: VORONOI ==================== -->
<section class="slide">
  <div class="s-header">
    <div>
      <div class="s-kicker">06 • Mô hình Vector Chương 3B</div>
      <div class="s-title">Phân hoạch Vùng Phục vụ bằng Đa giác Voronoi / Thiessen (319 Vùng)</div>
    </div>
    <div class="s-num">07 / 12</div>
  </div>
  <div class="s-body" style="gap:12px;">
    <div class="img-box" style="flex:1.4;">
      <img src="{img_03}" alt="Voronoi Thiessen" />
    </div>
    <div class="grid-3">
      <div class="card card-blue">
        <h3>Trường học</h3>
        <p>Phân bố tương đối đều tại trung tâm Yên Hòa & Cầu Giấy; một số đa giác diện tích lớn hơn ở khu vực rìa phía Bắc Nghĩa Đô.</p>
      </div>
      <div class="card card-red">
        <h3>Bệnh viện & Cơ sở Y tế</h3>
        <p>Số lượng ít hơn nên diện tích vùng gánh tải mỗi đa giác lớn nhất; vai trò hỗ trợ từ các cơ sở vùng đệm (+2 km) rất rõ nét.</p>
      </div>
      <div class="card card-green">
        <h3>Trạm xe buýt</h3>
        <p>Đa giác nhỏ và dày đặc dọc các trục lớn (Xuân Thủy, Hoàng Quốc Việt, Trần Duy Hưng); thưa dần khi vào sâu trong lõi khu đô thị.</p>
      </div>
    </div>
  </div>
  <div class="s-footer">
    <span>Tạo từ tập điểm POI (gồm vùng đệm +2 km) bằng scipy.spatial.Voronoi và cắt theo ranh giới 3 phường mới</span>
    <span>Màu đỏ đậm = vùng gánh tải rộng hơn</span>
  </div>
</section>

<!-- ==================== SLIDE 8: COMPONENT SCORES ==================== -->
<section class="slide">
  <div class="s-header">
    <div>
      <div class="s-kicker">07 • Kết quả Phân tích Thành phần</div>
      <div class="s-title">Bản đồ Điểm Tiếp cận Thành phần trên Lưới 100m × 100m (1.367 Ô lưới)</div>
    </div>
    <div class="s-num">08 / 12</div>
  </div>
  <div class="s-body" style="gap:14px;">
    <div class="img-box" style="flex:1.45;">
      <img src="{img_04}" alt="Điểm thành phần" />
    </div>
    <div class="grid-3">
      <div class="card card-blue" style="display:flex; justify-content:space-between; align-items:center;">
        <div>
          <div style="font-size:12px; font-weight:700; color:#1d4ed8;">TRƯỜNG HỌC (ĐI BỘ)</div>
          <div style="font-size:12px; color:#475569; margin-top:2px;">TB mạng đường: <strong>{mean_d_s:.0f} m</strong></div>
        </div>
        <div class="kpi-val text-blue">{mean_sc_s:.1f}</div>
      </div>
      <div class="card card-red" style="display:flex; justify-content:space-between; align-items:center;">
        <div>
          <div style="font-size:12px; font-weight:700; color:#b91c1c;">BỆNH VIỆN / Y TẾ (XE MÁY)</div>
          <div style="font-size:12px; color:#475569; margin-top:2px;">TB mạng đường: <strong>{mean_d_h:.0f} m</strong></div>
        </div>
        <div class="kpi-val text-red">{mean_sc_h:.1f}</div>
      </div>
      <div class="card card-green" style="display:flex; justify-content:space-between; align-items:center;">
        <div>
          <div style="font-size:12px; font-weight:700; color:#047857;">TRẠM XE BUÝT (ĐI BỘ)</div>
          <div style="font-size:12px; color:#475569; margin-top:2px;">TB mạng đường: <strong>{mean_d_b:.0f} m</strong></div>
        </div>
        <div class="kpi-val text-green">{mean_sc_b:.1f}</div>
      </div>
    </div>
  </div>
  <div class="s-footer">
    <span>Mô hình lưới đều 100m × 100m (tương đương cấu trúc Raster đa lớp Chương 4)</span>
    <span>Thang điểm chuẩn hóa [0 – 100]</span>
  </div>
</section>

<!-- ==================== SLIDE 9: COMPOSITE CAI & UNDERSERVED ==================== -->
<section class="slide">
  <div class="s-header">
    <div>
      <div class="s-kicker">08 • Kết quả Chồng lớp Tổng hợp</div>
      <div class="s-title">Bản đồ Chỉ số Tiếp cận Tổng hợp (CAI) & Nhận diện Vùng lõm Ưu tiên</div>
    </div>
    <div class="s-num">09 / 12</div>
  </div>
  <div class="s-body grid-2-map">
    <div class="img-box">
      <img src="{img_05}" alt="CAI và vùng lõm" />
    </div>
    <div style="display:flex; flex-direction:column; gap:12px;">
      <div class="card card-green">
        <h3>Đánh giá chung toàn khu vực Cầu Giấy</h3>
        <p>Phần lớn diện tích khu vực 3 phường mới đạt mức <strong>Tốt đến Rất tốt (CAI 75–95)</strong>, khẳng định hạ tầng xã hội và giao thông công cộng khu vực nội đô phát triển đồng bộ.</p>
      </div>
      <div class="card">
        <h3>Danh sách Cụm Vùng lõm Tiếp cận (CAI &lt; 50 hoặc thiếu ≥ 2 chuẩn)</h3>
        <table style="margin-top:8px;">
          <thead>
            <tr>
              <th>Mã</th>
              <th>Phường</th>
              <th class="num">Diện tích</th>
              <th class="num">CAI TB</th>
              <th>Thiếu hụt chính</th>
              <th>Tọa độ tâm</th>
            </tr>
          </thead>
          <tbody>{uz_rows_html}</tbody>
        </table>
      </div>
      <div class="card card-blue">
        <h3>Ý nghĩa cho quy hoạch đô thị</h3>
        <p>Hệ thống chỉ rõ tọa độ các điểm lõm cục bộ (khu công viên/ô đất lớn ít đường xuyên qua hoặc sâu trong ngõ xa trục xe buýt) để đề xuất mở thêm tuyến xe buýt gom mini (<em>feeder bus</em>) và lối đi bộ kết nối.</p>
      </div>
    </div>
  </div>
  <div class="s-footer">
    <span>Chồng lớp kịch bản Cân bằng: Trường học 35% + Bệnh viện/Y tế 35% + Trạm xe buýt 30%</span>
    <span>Hệ tọa độ: UTM Zone 48N (EPSG:32648)</span>
  </div>
</section>

<!-- ==================== SLIDE 10: 3-WARD RANKING ==================== -->
<section class="slide">
  <div class="s-header">
    <div>
      <div class="s-kicker">09 • Thống kê So sánh theo Phường</div>
      <div class="s-title">Xếp hạng 3 Phường mới & Phân tích Độ nhạy theo 4 Kịch bản Dân cư</div>
    </div>
    <div class="s-num">10 / 12</div>
  </div>
  <div class="s-body" style="gap:14px;">
    <div class="img-box" style="flex:1.25;">
      <img src="{img_06}" alt="Xếp hạng 3 phường" />
    </div>
    <table>
      <thead>
        <tr>
          <th>Hạng</th>
          <th>Phường mới (2025+)</th>
          <th class="num">Diện tích</th>
          <th class="num">Trường / Y tế / Buýt</th>
          <th class="num">Điểm Trường</th>
          <th class="num">Điểm Y tế</th>
          <th class="num">Điểm Buýt</th>
          <th class="num">CAI Cân bằng</th>
          <th class="num">% Vùng lõm</th>
        </tr>
      </thead>
      <tbody>{ward_rows_html}</tbody>
    </table>
  </div>
  <div class="s-footer">
    <span>Phường Yên Hòa dẫn đầu cả 3 thành phần (CAI 88,0); Phường Nghĩa Đô bao trọn ĐH Điện Lực & Bệnh viện E</span>
    <span>Xuất tự động từ ward_accessibility_summary.csv</span>
  </div>
</section>

<!-- ==================== SLIDE 11: LIVE WEBGIS DEMO ==================== -->
<section class="slide">
  <div class="s-header">
    <div>
      <div class="s-kicker">10 • Trình diễn Hệ thống Thực tế</div>
      <div class="s-title">Ứng dụng WebGIS Tương tác: React 18 + MapLibre GL JS 3D + FastAPI</div>
    </div>
    <div class="s-num">11 / 12</div>
  </div>
  <div class="s-body" style="gap:14px;">
    <div class="grid-3" style="flex:1;">
      <div class="card">
        <h3>🗺️ Bản đồ Vector 3D 60 FPS</h3>
        <ul>
          <li>4 nền miễn phí không cần API key: <strong>Mặc định (Bright)</strong>, <strong>3D Phố (Liberty 3D)</strong>, <strong>GIS Sáng</strong>, <strong>Ảnh Vệ tinh Esri</strong>.</li>
          <li>Chèn lớp màu GIS dưới lớp nhãn đường để giữ tên phố tiếng Việt sắc nét như Google Maps / VietMap.</li>
          <li>Hỗ trợ bật <strong>Cột 3D CAI</strong> trực quan hóa điểm số theo độ cao.</li>
        </ul>
      </div>
      <div class="card">
        <h3>🧭 Truy vấn 2 Chiều & Định tuyến Live</h3>
        <ul>
          <li><strong>Click bất kỳ vị trí nào</strong> → API Dijkstra vẽ <strong>3 tuyến đường thực tế</strong> có viền trắng tới Trường, Y tế & Xe buýt gần nhất.</li>
          <li><strong>Tìm kiếm tiếng Việt không dấu</strong> tức thì (Trường, Y tế, Buýt, Phường, ĐH Điện Lực).</li>
          <li>Kéo <strong>thanh trượt trọng số</strong> đổi màu 1.367 ô lưới trực tiếp trên GPU.</li>
        </ul>
      </div>
      <div class="card">
        <h3>⚡ Hiệu năng & Kiểm thử Tự động</h3>
        <ul>
          <li>Nén <strong>GZip + simplify hình học + 5 chữ số thập phân</strong>: giảm dung lượng nạp GPU <strong>&gt; 5 lần</strong> (3,4 MB → 640 KB).</li>
          <li>Lazy-load Voronoi/Isochrone, gỡ <code>backdrop-blur</code> trên WebGL canvas cho khung hình mượt 60 FPS.</li>
          <li><strong>13/13 kiểm thử pytest PASSED</strong> (0 lỗi Console/Network).</li>
        </ul>
      </div>
    </div>
    <div class="card card-dark" style="display:flex; justify-content:space-between; align-items:center; padding:16px 24px;">
      <div>
        <div style="font-size:12px; color:#93c5fd; font-weight:700; text-transform:uppercase;">Kịch bản Demo trực tiếp trên trình duyệt</div>
        <div style="font-size:16px; font-weight:700; margin-top:4px;">1) Cổng ĐH Điện Lực (Nghĩa Đô) → 2) Đổi trọng số Sinh viên → 3) Buffer vs Network & Voronoi → 4) Bật 3D Phố & Thống kê</div>
      </div>
      <div style="background:#2563eb; padding:10px 18px; border-radius:10px; font-family:Consolas,monospace; font-size:14px; font-weight:700;">
        http://127.0.0.1:8000
      </div>
    </div>
  </div>
  <div class="s-footer">
    <span>Khởi chạy trọn gói 1 lệnh duy nhất: .\\run_webgis.ps1</span>
    <span>Mã nguồn mở sẵn sàng chia sẻ trên GitHub</span>
  </div>
</section>

<!-- ==================== SLIDE 12: CONCLUSION & Q&A ==================== -->
<section class="slide slide-dark">
  <div class="cover-top">
    <div><strong>KẾT LUẬN, KIẾN NGHỊ & HƯỚNG PHÁT TRIỂN</strong></div>
    <div>12 / 12</div>
  </div>
  <div style="display:grid; grid-template-columns:1fr 1fr 1fr; gap:20px; margin:auto 0;">
    <div style="background:rgba(255,255,255,0.1); border:1px solid rgba(255,255,255,0.2); border-radius:16px; padding:22px;">
      <div style="font-size:13px; color:#93c5fd; font-weight:700; margin-bottom:10px;">01 • KẾT LUẬN CHÍNH</div>
      <ul style="font-size:14px; line-height:1.55; color:#f1f5f9;">
        <li>Hoàn thiện hệ thống WebGIS 3 tầng bám sát 8 chương học phần HTTTKG.</li>
        <li>Định lượng rõ sai số của Buffer so với phân tích mạng lưới đường bộ thực tế.</li>
        <li>Xây dựng thành công mô hình đánh giá tổng hợp 3 tiện ích theo địa giới 3 phường mới 2025–2026.</li>
      </ul>
    </div>
    <div style="background:rgba(255,255,255,0.1); border:1px solid rgba(255,255,255,0.2); border-radius:16px; padding:22px;">
      <div style="font-size:13px; color:#6ee7b7; font-weight:700; margin-bottom:10px;">02 • KIẾN NGHỊ QUY HOẠCH</div>
      <ul style="font-size:14px; line-height:1.55; color:#f1f5f9;">
        <li>Mở rộng mạng lưới xe buýt gom mini (<em>feeder bus</em>) kết nối lõi dân cư với trục Metro Nhổn – Ga Hà Nội.</li>
        <li>Ưu tiên bổ sung điểm dừng buýt và lối đi bộ xuyên khu vực tại 2 cụm vùng lõm vừa định vị.</li>
        <li>Tăng cường năng lực y tế cơ sở tại khu vực phía Bắc Nghĩa Đô.</li>
      </ul>
    </div>
    <div style="background:rgba(255,255,255,0.1); border:1px solid rgba(255,255,255,0.2); border-radius:16px; padding:22px;">
      <div style="font-size:13px; color:#fde68a; font-weight:700; margin-bottom:10px;">03 • HƯỚNG PHÁT TRIỂN</div>
      <ul style="font-size:14px; line-height:1.55; color:#f1f5f9;">
        <li>Tích hợp vận tốc giao thông thực theo khung giờ cao điểm sáng/chiều.</li>
        <li>Áp dụng mô hình cung–cầu có trọng số quy mô <strong>E2SFCA</strong> (số giường bệnh / chỉ tiêu lớp học).</li>
        <li>Bổ sung lớp ga đường sắt đô thị và mật độ dân số WorldPop 100m.</li>
      </ul>
    </div>
  </div>
  <div class="cover-footer">
    <div style="font-size:22px; font-weight:800; color:#ffffff;">Cảm ơn Thầy và các bạn đã lắng nghe! — Q&A</div>
    <div>Khoa Điện toán & Công nghệ số năng lượng — Trường Đại học Điện Lực</div>
  </div>
</section>

</body>
</html>
"""
    return html


def main() -> Path:
    ensure_directories()
    browser = _find_browser()
    html_content = build_slides_html()

    tmp_html = REPORT_DIR / "_slides_temp.html"
    out_pdf = REPORT_DIR / "Slide_Thuyet_Trinh_CauGiay_WebGIS_3D.pdf"
    tmp_html.write_text(html_content, encoding="utf-8")

    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={out_pdf.resolve()}",
        tmp_html.resolve().as_uri(),
    ]
    logger.info("Rendering 12-slide 16:9 PDF via %s...", browser.name)
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    tmp_html.unlink(missing_ok=True)
    if res.returncode != 0 or not out_pdf.exists():
        raise RuntimeError(f"Edge PDF rendering failed (rc={res.returncode}): {res.stderr}")

    size_mb = out_pdf.stat().st_size / (1024 * 1024)
    logger.info("Successfully generated presentation PDF: %s (%.2f MB)", out_pdf, size_mb)
    return out_pdf


if __name__ == "__main__":
    main()
