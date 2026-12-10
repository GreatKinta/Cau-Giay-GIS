"""Step 4: Export publication-grade 300 DPI Cartographic Thematic Maps & Charts (Chapter 7).

Every exported map includes standard cartographic elements:
  - Title & subtitle
  - Legend / Colorbar
  - Scale bar (meters/km)
  - North arrow
  - Coordinate grid ticks (UTM 48N meters)
  - Data source & CRS caption
"""

from __future__ import annotations

import logging
from typing import Optional

import contextily as ctx
import geopandas as gpd
import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import (
    CRS_METRIC,
    CRS_WEB_MERCATOR,
    FACILITY_SPECS,
    GPKG_PATH,
    MAPS_DIR,
    TABLES_DIR,
    ensure_directories,
)

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Use clean sans-serif font with full Vietnamese glyph support on Windows
plt.rcParams["font.sans-serif"] = ["Segoe UI", "Arial", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def _add_north_arrow(ax, x: float = 0.94, y: float = 0.92, size: float = 0.05) -> None:
    ax.annotate(
        "N",
        xy=(x, y),
        xytext=(x, y - size - 0.03),
        xycoords="axes fraction",
        textcoords="axes fraction",
        ha="center",
        va="center",
        fontsize=11,
        fontweight="bold",
        color="#111827",
        arrowprops=dict(arrowstyle="-|>", facecolor="#111827", edgecolor="#111827", lw=1.6),
        bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="#D1D5DB", alpha=0.88),
        zorder=20,
    )


def _add_scale_bar(ax, length_m: int = 1000) -> None:
    """Draw a clean metric scale bar on an EPSG:32648 axes."""
    xmin, xmax = ax.get_xlim()
    ymin, ymax = ax.get_ylim()
    bar_x = xmin + (xmax - xmin) * 0.05
    bar_y = ymin + (ymax - ymin) * 0.05
    bar_h = (ymax - ymin) * 0.012

    # White backdrop
    pad_x = length_m * 0.12
    pad_y = bar_h * 2.4
    ax.add_patch(
        mpatches.FancyBboxPatch(
            (bar_x - pad_x, bar_y - pad_y * 0.55),
            length_m + 2 * pad_x,
            bar_h + pad_y * 1.9,
            boxstyle="round,pad=0.02",
            facecolor="white",
            edgecolor="#D1D5DB",
            alpha=0.88,
            zorder=18,
        )
    )
    # Alternating segments
    half = length_m / 2
    ax.add_patch(mpatches.Rectangle((bar_x, bar_y), half, bar_h, facecolor="#111827", edgecolor="#111827", zorder=19))
    ax.add_patch(mpatches.Rectangle((bar_x + half, bar_y), half, bar_h, facecolor="white", edgecolor="#111827", zorder=19))

    label_end = f"{length_m // 1000} km" if length_m >= 1000 else f"{length_m} m"
    ax.text(bar_x, bar_y + bar_h * 1.4, "0", fontsize=8.5, ha="center", va="bottom", color="#111827", zorder=20)
    ax.text(bar_x + half, bar_y + bar_h * 1.4, f"{int(half)} m", fontsize=8.5, ha="center", va="bottom", color="#111827", zorder=20)
    ax.text(bar_x + length_m, bar_y + bar_h * 1.4, label_end, fontsize=8.5, ha="center", va="bottom", fontweight="bold", color="#111827", zorder=20)


def _style_map_axes(ax, title: str, subtitle: str = "", bg_roads: Optional[gpd.GeoDataFrame] = None) -> None:
    ax.set_facecolor("#F8FAFC")
    if bg_roads is not None and not bg_roads.empty:
        bg_roads.plot(ax=ax, linewidth=0.35, color="#CBD5E1", alpha=0.65, zorder=1)

    ax.set_title(title, fontsize=12.5, fontweight="bold", pad=28, color="#0F172A")
    if subtitle:
        ax.text(0.5, 1.018, subtitle, transform=ax.transAxes, ha="center", va="bottom", fontsize=9.2, color="#475569")

    ax.grid(True, linestyle="--", linewidth=0.45, color="#94A3B8", alpha=0.55)
    ax.ticklabel_format(style="plain", axis="both")
    ax.tick_params(labelsize=8, colors="#334155")
    ax.set_xlabel("Đông (m) — UTM Zone 48N (EPSG:32648)", fontsize=8.5, color="#334155")
    ax.set_ylabel("Bắc (m) — UTM Zone 48N (EPSG:32648)", fontsize=8.5, color="#334155")
    _add_north_arrow(ax)
    _add_scale_bar(ax, length_m=1000)


def _label_wards(ax, wards_m: gpd.GeoDataFrame, fontsize: float = 8.0) -> None:
    for _, row in wards_m.iterrows():
        pt = row.geometry.representative_point()
        ax.text(
            pt.x,
            pt.y,
            row["ward_name"],
            fontsize=fontsize,
            fontweight="bold",
            ha="center",
            va="center",
            color="#0F172A",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="none", alpha=0.72),
            zorder=15,
        )


def _add_footer(fig, source_text: str = "Nguồn dữ liệu: OpenStreetMap & Tổng hợp phân tích GIS | Hệ tọa độ: WGS 84 / UTM Zone 48N (EPSG:32648)") -> None:
    fig.text(0.5, 0.012, source_text, ha="center", va="bottom", fontsize=8, color="#64748B", style="italic")


def map_01_overview_pois(district_m, wards_m, pois_m, road_edges_m) -> None:
    fig, ax = plt.subplots(figsize=(10, 10.5), dpi=300)

    # Clip road edges visually to slightly outside district
    clip_box = district_m.geometry.buffer(300).iloc[0]
    roads_vis = road_edges_m[road_edges_m.intersects(clip_box)]
    roads_vis.plot(ax=ax, linewidth=0.45, color="#94A3B8", alpha=0.65, zorder=2)

    wards_m.plot(ax=ax, facecolor="#E2E8F0", edgecolor="#1E293B", linewidth=1.1, alpha=0.35, zorder=3)
    district_m.boundary.plot(ax=ax, edgecolor="#0F172A", linewidth=2.0, zorder=4)

    pois_in = pois_m[pois_m["in_cau_giay"]]
    markers = {"school": ("s", 36), "hospital": ("P", 48), "bus": ("o", 20)}
    for cat in ("bus", "school", "hospital"):
        sub = pois_in[pois_in["type_code"] == cat]
        m, s = markers[cat]
        sub.plot(
            ax=ax,
            color=FACILITY_SPECS[cat]["color"],
            marker=m,
            markersize=s,
            edgecolor="white",
            linewidth=0.5,
            alpha=0.92,
            label=f"{FACILITY_SPECS[cat]['type_name']} ({len(sub)})",
            zorder=10,
        )

    _label_wards(ax, wards_m, fontsize=8.5)
    xmin, ymin, xmax, ymax = district_m.total_bounds
    pad = 450
    ax.set_xlim(xmin - pad, xmax + pad)
    ax.set_ylim(ymin - pad, ymax + pad)

    _style_map_axes(
        ax,
        title="BẢN ĐỒ HIỆN TRẠNG PHÂN BỐ TIỆN ÍCH & MẠNG LƯỚI GIAO THÔNG QUẬN CẦU GIẤY",
        subtitle="Tổng hợp 3 nhóm tiện ích thiết yếu: Trường học, Bệnh viện/Y tế và Trạm xe buýt",
    )
    ax.legend(loc="lower right", frameon=True, facecolor="white", framealpha=0.92, fontsize=9, title="Chú giải đối tượng", title_fontsize=9.5)
    _add_footer(fig)
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    fig.savefig(MAPS_DIR / "01_hien_trang_tien_ich_cau_giay.png", dpi=300)
    plt.close(fig)
    logger.info("Exported 01_hien_trang_tien_ich_cau_giay.png")


def map_02_buffer_vs_network(district_m, wards_m, pois_m, buffers_all, isochrones_all) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(17, 6.8), dpi=300)
    specs_order = [
        ("bus", 500.0, "Trạm xe buýt (500m đi bộ — QCVN)"),
        ("school", 1000.0, "Trường học (1.000m đi bộ — QCVN)"),
        ("hospital", 2000.0, "Bệnh viện/Y tế (2.000m xe máy)"),
    ]
    dist_area = district_m.geometry.area.iloc[0] / 1e6

    for ax, (cat, thresh, label) in zip(axes, specs_order):
        buf = buffers_all[(buffers_all["type_code"] == cat) & (buffers_all["threshold_m"] == thresh)]
        iso = isochrones_all[(isochrones_all["type_code"] == cat) & (isochrones_all["threshold_m"] == thresh)]
        pois_in = pois_m[(pois_m["type_code"] == cat) & (pois_m["in_cau_giay"])]

        wards_m.plot(ax=ax, facecolor="#F1F5F9", edgecolor="#64748B", linewidth=0.7, zorder=2)
        if not buf.empty:
            buf.plot(ax=ax, facecolor="#FCA5A5", edgecolor="#DC2626", linewidth=0.9, alpha=0.55, zorder=3)
        if not iso.empty:
            iso.plot(ax=ax, facecolor="#34D399", edgecolor="#047857", linewidth=0.9, alpha=0.72, zorder=4)
        district_m.boundary.plot(ax=ax, edgecolor="#0F172A", linewidth=1.4, zorder=5)
        pois_in.plot(ax=ax, color="#1E293B", markersize=10, zorder=6)

        b_pct = float(buf["area_km2"].iloc[0]) / dist_area * 100 if not buf.empty else 0
        i_pct = float(iso["area_km2"].iloc[0]) / dist_area * 100 if not iso.empty else 0
        diff = max(0.0, b_pct - i_pct)

        ax.set_title(f"{label}\nBuffer: {b_pct:.1f}% vs Mạng đường: {i_pct:.1f}% (Chênh +{diff:.1f}%)", fontsize=10, fontweight="bold", pad=10)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_facecolor("#F8FAFC")

    handles = [
        mpatches.Patch(facecolor="#34D399", edgecolor="#047857", alpha=0.75, label="Vùng tiếp cận thực tế (Network Isochrone)"),
        mpatches.Patch(facecolor="#FCA5A5", edgecolor="#DC2626", alpha=0.60, label="Phần đánh giá quá cao của Buffer đường chim bay"),
        mpatches.Patch(facecolor="#F1F5F9", edgecolor="#64748B", label="Vùng ngoài ngưỡng phục vụ"),
    ]
    fig.suptitle("SO SÁNH VÙNG PHỤC VỤ: ĐƯỜNG CHIM BAY (BUFFER) VÀ MẠNG LƯỚI ĐƯỜNG BỘ (NETWORK ISOCHRONE)", fontsize=13, fontweight="bold", y=0.98)
    fig.legend(handles=handles, loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.04), frameon=True, fontsize=9.5)
    _add_footer(fig)
    plt.tight_layout(rect=[0, 0.10, 1, 0.93])
    fig.savefig(MAPS_DIR / "02_so_sanh_buffer_vs_network.png", dpi=300)
    plt.close(fig)
    logger.info("Exported 02_so_sanh_buffer_vs_network.png")


def map_03_voronoi_thiessen(district_m, wards_m, pois_m, voronoi_all) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(17, 6.8), dpi=300)
    for ax, cat in zip(axes, ("school", "hospital", "bus")):
        vor_sub = voronoi_all[voronoi_all["type_code"] == cat]
        pois_in = pois_m[(pois_m["type_code"] == cat) & (pois_m["in_cau_giay"])]

        if not vor_sub.empty:
            vor_sub.plot(
                ax=ax,
                column="area_km2",
                cmap="YlOrRd",
                edgecolor="#334155",
                linewidth=0.6,
                alpha=0.80,
                legend=True,
                legend_kwds={"label": "Diện tích vùng Voronoi (km²)", "shrink": 0.65},
                zorder=3,
            )
        district_m.boundary.plot(ax=ax, edgecolor="#0F172A", linewidth=1.6, zorder=5)
        pois_in.plot(ax=ax, color="#0F172A", markersize=14, edgecolor="white", linewidth=0.4, zorder=6)

        ax.set_title(f"Đa giác Voronoi — {FACILITY_SPECS[cat]['type_name']}\n({len(vor_sub)} vùng phục vụ gần nhất)", fontsize=10.5, fontweight="bold")
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_facecolor("#F8FAFC")

    fig.suptitle("PHÂN HOẠCH VÙNG PHỤC VỤ BẰNG ĐA GIÁC VORONOI / THIESSEN (MÔ HÌNH VECTOR CHƯƠNG 3B)", fontsize=13, fontweight="bold", y=0.98)
    _add_footer(fig, "Ghi chú: Đa giác có diện tích càng lớn (màu đỏ đậm) phản ánh khu vực mật độ cơ sở thưa hơn, phạm vi gánh tải lớn hơn.")
    plt.tight_layout(rect=[0, 0.04, 1, 0.93])
    fig.savefig(MAPS_DIR / "03_da_giac_voronoi_thiessen.png", dpi=300)
    plt.close(fig)
    logger.info("Exported 03_da_giac_voronoi_thiessen.png")


def map_04_component_scores(district_m, wards_m, grid) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(17, 6.8), dpi=300)
    configs = [
        ("score_school", "dist_school_net_m", "Trường học (Đi bộ)"),
        ("score_hospital", "dist_hospital_net_m", "Bệnh viện & Y tế (Xe máy)"),
        ("score_bus", "dist_bus_net_m", "Trạm xe buýt (Đi bộ)"),
    ]
    for ax, (sc_col, d_col, title) in zip(axes, configs):
        grid.plot(
            ax=ax,
            column=sc_col,
            cmap="RdYlGn",
            vmin=0,
            vmax=100,
            edgecolor="none",
            alpha=0.90,
            legend=True,
            legend_kwds={"label": "Điểm tiếp cận (0–100)", "shrink": 0.65},
            zorder=3,
        )
        wards_m.boundary.plot(ax=ax, edgecolor="#1E293B", linewidth=0.9, zorder=4)
        district_m.boundary.plot(ax=ax, edgecolor="#0F172A", linewidth=1.5, zorder=5)
        mean_d = grid[d_col].mean()
        mean_s = grid[sc_col].mean()
        ax.set_title(f"{title}\nTB khoảng cách: {mean_d:.0f}m | Điểm TB: {mean_s:.1f}/100", fontsize=10.5, fontweight="bold")
        ax.set_xticks([])
        ax.set_yticks([])

    fig.suptitle("BẢN ĐỒ ĐIỂM TIẾP CẬN THÀNH PHẦN THEO MẠNG LƯỚI ĐƯỜNG BỘ (LƯỚI 100m × 100m)", fontsize=13, fontweight="bold", y=0.98)
    _add_footer(fig)
    plt.tight_layout(rect=[0, 0.04, 1, 0.93])
    fig.savefig(MAPS_DIR / "04_diem_tiep_can_thanh_phan.png", dpi=300)
    plt.close(fig)
    logger.info("Exported 04_diem_tiep_can_thanh_phan.png")


def map_05_composite_cai_and_underserved(district_m, wards_m, grid, underserved_zones, road_edges_m) -> None:
    fig, ax = plt.subplots(figsize=(10.5, 10.5), dpi=300)

    clip_box = district_m.geometry.buffer(600).iloc[0]
    roads_vis = road_edges_m[road_edges_m.intersects(clip_box)]

    grid.plot(
        ax=ax,
        column="cai_balanced",
        cmap="RdYlGn",
        vmin=15,
        vmax=100,
        edgecolor="none",
        alpha=0.88,
        legend=True,
        legend_kwds={"label": "Chỉ số Tiếp cận Tổng hợp — CAI (0–100)", "shrink": 0.68, "pad": 0.02},
        zorder=3,
    )
    wards_m.boundary.plot(ax=ax, edgecolor="#1E293B", linewidth=1.1, zorder=5)
    district_m.boundary.plot(ax=ax, edgecolor="#0F172A", linewidth=2.0, zorder=6)

    if not underserved_zones.empty:
        underserved_zones.boundary.plot(ax=ax, edgecolor="#7F1D1D", linewidth=1.8, linestyle="--", zorder=8)
        for _, z in underserved_zones.head(6).iterrows():
            pt = z.geometry.representative_point()
            ax.text(
                pt.x,
                pt.y,
                z["zone_id"],
                fontsize=8,
                fontweight="bold",
                color="white",
                ha="center",
                va="center",
                bbox=dict(boxstyle="circle,pad=0.22", facecolor="#991B1B", edgecolor="white", linewidth=0.8),
                zorder=16,
            )

    _label_wards(ax, wards_m, fontsize=8.5)
    xmin, ymin, xmax, ymax = district_m.total_bounds
    pad = 450
    ax.set_xlim(xmin - pad, xmax + pad)
    ax.set_ylim(ymin - pad, ymax + pad)

    _style_map_axes(
        ax,
        title="BẢN ĐỒ CHỈ SỐ TIẾP CẬN TỔNG HỢP (CAI) & VÙNG LÕM TIẾP CẬN QUẬN CẦU GIẤY",
        subtitle="Chồng lớp đa tiêu chí (Trường học 35% + Bệnh viện/Y tế 35% + Trạm xe buýt 30%) | Vùng viền đỏ đứt nét: Vùng lõm ưu tiên",
        bg_roads=roads_vis,
    )
    _add_footer(fig)
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    fig.savefig(MAPS_DIR / "05_chi_so_tong_hop_CAI_va_vung_lom.png", dpi=300)
    plt.close(fig)
    logger.info("Exported 05_chi_so_tong_hop_CAI_va_vung_lom.png")


def map_06_ward_ranking_charts(ward_summary: gpd.GeoDataFrame) -> None:
    df = ward_summary.drop(columns=["geometry"]).sort_values("mean_cai_balanced", ascending=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6.2), dpi=300)

    # Left: Grouped horizontal bars of component scores & CAI balanced
    y = np.arange(len(df))
    h = 0.20
    ax1.barh(y + 1.5 * h, df["mean_cai_balanced"], height=h, color="#0F172A", label="CAI Tổng hợp")
    ax1.barh(y + 0.5 * h, df["mean_score_school"], height=h, color="#2563EB", label="Trường học")
    ax1.barh(y - 0.5 * h, df["mean_score_hospital"], height=h, color="#DC2626", label="Bệnh viện/Y tế")
    ax1.barh(y - 1.5 * h, df["mean_score_bus"], height=h, color="#059669", label="Trạm xe buýt")

    ax1.set_yticks(y)
    ax1.set_yticklabels(df["ward_name"], fontsize=9.5, fontweight="bold")
    ax1.set_xlim(0, 108)
    ax1.set_xlabel("Điểm tiếp cận trung bình (0–100)", fontsize=9.5)
    ax1.set_title("Xếp hạng 3 Phường mới theo Chỉ số Tiếp cận (CAI & Thành phần)", fontsize=11, fontweight="bold")
    ax1.grid(axis="x", linestyle="--", alpha=0.5)
    ax1.legend(loc="lower right", fontsize=8.5)

    for idx, val in enumerate(df["mean_cai_balanced"]):
        ax1.text(val + 1.0, idx + 1.5 * h, f"{val:.1f}", va="center", fontsize=8.5, fontweight="bold", color="#0F172A")

    # Right: Comparison across 4 demographic weighting scenarios
    df_top = df.sort_values("mean_cai_balanced", ascending=False)
    x = np.arange(len(df_top))
    ax2.plot(x, df_top["mean_cai_balanced"], marker="o", lw=2.2, color="#0F172A", label="Cân bằng (15-min city)")
    ax2.plot(x, df_top["mean_cai_young_family"], marker="s", lw=1.8, linestyle="--", color="#2563EB", label="Gia đình có con nhỏ")
    ax2.plot(x, df_top["mean_cai_elderly"], marker="^", lw=1.8, linestyle="-.", color="#DC2626", label="Người cao tuổi")
    ax2.plot(x, df_top["mean_cai_student"], marker="D", lw=1.8, linestyle=":", color="#059669", label="Sinh viên (ĐH Điện Lực)")

    ax2.set_xticks(x)
    ax2.set_xticklabels(df_top["ward_name"], rotation=25, ha="right", fontsize=9)
    ax2.set_ylim(30, 100)
    ax2.set_ylabel("Chỉ số CAI trung bình (0–100)", fontsize=9.5)
    ax2.set_title("Độ nhạy Xếp hạng Phường theo 4 Kịch bản Trọng số Dân cư", fontsize=11, fontweight="bold")
    ax2.grid(True, linestyle="--", alpha=0.5)
    ax2.legend(loc="lower left", fontsize=8.5)

    fig.suptitle("PHÂN TÍCH THỐNG KÊ KHẢ NĂNG TIẾP CẬN GIỮA 3 PHƯỜNG MỚI KHU VỰC CẦU GIẤY", fontsize=13, fontweight="bold", y=0.98)
    _add_footer(fig)
    plt.tight_layout(rect=[0, 0.04, 1, 0.93])
    fig.savefig(MAPS_DIR / "06_bieu_do_so_sanh_8_phuong.png", dpi=300)
    plt.close(fig)
    logger.info("Exported 06_bieu_do_so_sanh_8_phuong.png")


def main() -> None:
    ensure_directories()
    district_m = gpd.read_file(GPKG_PATH, layer="district")
    wards_m = gpd.read_file(GPKG_PATH, layer="wards")
    pois_m = gpd.read_file(GPKG_PATH, layer="poi_facilities")
    road_edges_m = gpd.read_file(GPKG_PATH, layer="road_walk_edges")
    grid = gpd.read_file(GPKG_PATH, layer="accessibility_grid")
    buffers_all = gpd.read_file(GPKG_PATH, layer="service_buffers")
    isochrones_all = gpd.read_file(GPKG_PATH, layer="service_isochrones")
    voronoi_all = gpd.read_file(GPKG_PATH, layer="voronoi_zones")
    underserved_zones = gpd.read_file(GPKG_PATH, layer="underserved_zones")
    ward_summary = gpd.read_file(GPKG_PATH, layer="ward_summary")

    map_01_overview_pois(district_m, wards_m, pois_m, road_edges_m)
    map_02_buffer_vs_network(district_m, wards_m, pois_m, buffers_all, isochrones_all)
    map_03_voronoi_thiessen(district_m, wards_m, pois_m, voronoi_all)
    map_04_component_scores(district_m, wards_m, grid)
    map_05_composite_cai_and_underserved(district_m, wards_m, grid, underserved_zones, road_edges_m)
    map_06_ward_ranking_charts(ward_summary)

    logger.info("Step 4 (300 DPI static cartographic maps) completed successfully.")


if __name__ == "__main__":
    main()
