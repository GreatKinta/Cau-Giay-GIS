# BÁO CÁO CHUYÊN ĐỀ MÔN HỆ THỐNG THÔNG TIN KHÔNG GIAN (GIS)

**Đề tài:** Xây dựng Hệ thống GIS Đánh giá Tổng hợp Khả năng Tiếp cận Trường học, Bệnh viện và Trạm xe buýt tại Quận Cầu Giấy, Thành phố Hà Nội

**Học phần:** Hệ thống Thông tin Không gian — Giảng viên hướng dẫn: TS. Đào Nam Anh  
**Đơn vị:** Khoa Điện toán và Công nghệ số năng lượng — Trường Đại học Điện Lực (EPU)

---

## CHƯƠNG 1. TỔNG QUAN VÀ CƠ SỞ LÝ LUẬN

### 1.1. Tính cấp thiết của đề tài
Quận Cầu Giấy là một trong những quận đô thị hóa nhanh nhất phía Tây Hà Nội, tập trung mật độ dân số cao, nhiều trường đại học lớn (trong đó có Trường Đại học Điện Lực, ĐH Quốc gia Hà Nội, Học viện Báo chí & Tuyên truyền), các khu đô thị mới (Trung Hòa – Nhân Chính, Dịch Vọng, Yên Hòa) và các trục giao thông huyết mạch (Xuân Thủy – Cầu Giấy, Phạm Hùng, Trần Duy Hưng, Hoàng Quốc Việt). Việc đánh giá định lượng **khả năng tiếp cận đồng thời 3 nhóm tiện ích thiết yếu** (*Trường học – Bệnh viện/Y tế – Trạm xe buýt*) theo mô hình **"Đô thị 15 phút"** là cơ sở khoa học quan trọng hỗ trợ công tác quy hoạch hạ tầng xã hội và ra quyết định đầu tư công.

### 1.2. Mục tiêu và phạm vi nghiên cứu
- **Phạm vi không gian:** Toàn bộ khu vực Cầu Giấy theo **địa giới hành chính mới sau sắp xếp năm 2025** gồm **3 phường** (**Phường Cầu Giấy**, **Phường Nghĩa Đô**, **Phường Yên Hòa**) với tổng diện tích **12.463 km²** (trong đó **Phường Nghĩa Đô** bao trọn trụ sở Trường Đại học Điện Lực tại 235 Hoàng Quốc Việt).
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
| Trường học (`school`) | 97 | 218 | 315 | Đi bộ (~4,5 km/h) |
| Bệnh viện & Cơ sở y tế (`hospital`) | 15 | 51 | 66 | Xe máy/Ô tô (~21 km/h) |
| Trạm xe buýt (`bus`) | 139 | 345 | 484 | Đi bộ (~4,5 km/h) |

![Bản đồ hiện trạng phân bố tiện ích quận Cầu Giấy](../outputs/maps/01_hien_trang_tien_ich_cau_giay.png)

---

## CHƯƠNG 3. KIẾN TRÚC HỆ THỐNG VÀ PHƯƠNG PHÁP NGHIÊN CỨU

### 3.1. Mô hình & Cấu trúc dữ liệu (Liên hệ Chương 3 & 4 giáo trình)
- **CSDL Quan hệ chuẩn hóa 3NF (`cau_giay_gis.gpkg`):** Tách bảng danh mục `facility_types` (khóa chính `type_code`), bảng ranh giới `wards` (`ward_id`), bảng thực thể `poi_facilities` (chứa khóa ngoại `type_code`, `ward_id`), lớp lưới phân tích `accessibility_grid` và bảng tổng hợp `ward_summary`.
- **Kết hợp 3 mô hình không gian:**
  1. **Vector Topology (Cung–Nút):** Đồ thị đường bộ `walk` (vô hướng) và `drive` (có hướng giữ đường một chiều) để chạy thuật toán **Multi-source Dijkstra**.
  2. **Đa giác Voronoi / Thiessen:** Phân hoạch không gian phục vụ gần nhất của từng điểm tiện ích (minh họa lý thuyết Chương 3B).
  3. **Lưới ô vuông đều `100m × 100m` (1367 ô lưới):** Tương đương mô hình Raster đa lớp giúp chồng lớp định lượng 3 tiêu chí thành chỉ số tổng hợp.

### 3.2. Công thức tính Chỉ số Tiếp cận Tổng hợp (CAI)
Khoảng cách mạng lưới thực tế $d_k$ (mét) từ tâm mỗi ô lưới tới tiện ích gần nhất nhóm $k$ được chuẩn hóa về thang điểm $[0, 100]$ bằng hàm suy giảm Gaussian:

$$S_k(d_k) = 100 \cdot \exp\left(-\frac{d_k^2}{2\sigma_k^2}\right)$$

Chỉ số Tiếp cận Tổng hợp **CAI (Composite Accessibility Index)** được tính bằng phép chồng lớp có trọng số:

$$\text{CAI}_i = w_{\text{school}} \cdot S_{\text{school},i} + w_{\text{hospital}} \cdot S_{\text{hospital},i} + w_{\text{bus}} \cdot S_{\text{bus},i}, \quad \sum w_k = 1$$

Hệ thống đánh giá đồng thời **4 kịch bản trọng số**: *Cân bằng* (35/35/30), *Gia đình có con nhỏ* (55/25/20), *Người cao tuổi* (10/55/35) và *Sinh viên* (15/25/60).

---

## CHƯƠNG 4. KẾT QUẢ PHÂN TÍCH VÀ THẢO LUẬN

### 4.1. So sánh phương pháp: Euclidean Buffer vs Network Analysis & Voronoi
Kết quả đối chiếu chứng minh rõ hạn chế của phương pháp vẽ vòng tròn Buffer đường chim bay truyền thống so với phân tích theo mạng lưới giao thông thực tế:

| Nhóm tiện ích | Ngưỡng (m) | DT Buffer (km²) | % Buffer | DT Mạng đường (km²) | % Mạng đường | Buffer đánh giá quá cao (%) |
| --- | --- | --- | --- | --- | --- | --- |
| Trường học | 500 | 12.2268 | 98.1 | 11.239 | 90.2 | 7.9 |
| Trường học | 1000 | 12.4626 | 100.0 | 11.8748 | 95.3 | 4.7 |
| Bệnh viện & Cơ sở y tế | 1000 | 12.4576 | 100.0 | 9.9788 | 80.1 | 19.9 |
| Bệnh viện & Cơ sở y tế | 2000 | 12.4626 | 100.0 | 11.5239 | 92.5 | 7.5 |
| Trạm xe buýt | 300 | 11.6476 | 93.5 | 10.2616 | 82.3 | 11.1 |
| Trạm xe buýt | 500 | 12.4626 | 100.0 | 11.7223 | 94.1 | 5.9 |

![So sánh Buffer và Network Isochrone](../outputs/maps/02_so_sanh_buffer_vs_network.png)

![Đa giác Voronoi Thiessen](../outputs/maps/03_da_giac_voronoi_thiessen.png)

### 4.2. Đánh giá khả năng tiếp cận từng thành phần và Chỉ số Tổng hợp (CAI)
- **Phường có khả năng tiếp cận tốt nhất:** **Yên Hòa** đạt **CAI = 88.0/100** (tỉ lệ diện tích vùng lõm chỉ 0.0%).
- **Phường cần ưu tiên cải thiện nhất:** **Nghĩa Đô** có **CAI = 82.5/100** (tỉ lệ diện tích vùng lõm 0.4%).

| Hạng | Phường | DT (km²) | Trường | Y tế | Buýt | TB Trường (m) | TB Y tế (m) | TB Buýt (m) | CAI TB | % Vùng lõm |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Yên Hòa | 4.129 | 40 | 3 | 46 | 306.4 | 696.6 | 263.4 | 88.0 | 0.0 |
| 2 | Cầu Giấy | 3.931 | 25 | 6 | 54 | 419.5 | 813.0 | 281.5 | 83.4 | 3.3 |
| 3 | Nghĩa Đô | 4.403 | 32 | 6 | 39 | 379.1 | 864.4 | 320.5 | 82.5 | 0.4 |

![Điểm tiếp cận thành phần](../outputs/maps/04_diem_tiep_can_thanh_phan.png)

![Bản đồ chỉ số tổng hợp CAI và vùng lõm](../outputs/maps/05_chi_so_tong_hop_CAI_va_vung_lom.png)

![Biểu đồ xếp hạng 8 phường](../outputs/maps/06_bieu_do_so_sanh_8_phuong.png)

### 4.3. Kiểm chứng thực tế tại các địa điểm tiêu biểu (Spot-Check)
Kết quả truy vấn không gian trực tiếp trên hệ thống tại 6 địa điểm thực tế quen thuộc (bao gồm trụ sở **Trường Đại học Điện Lực**):

| Địa điểm khảo sát | Phường | CAI Cân bằng | Trường gần nhất (m) | Y tế gần nhất (m) | Xe buýt gần nhất (m) |
| --- | --- | --- | --- | --- | --- |
| Trường Đại học Điện Lực (235 Hoàng Quốc Việt) | Nghĩa Đô | 85.4 | Mầm non Nắng Ban Mai (373m) | Trạm Y tế phường Nghĩa Đô (1293m) | Điểm dừng xe buýt #5 (105m) |
| Bệnh viện E (Trần Cung) | Nghĩa Đô | 94.2 | Trường Liên cấp Everest (396m) | Trung tâm Nghiên cứu và Ứng dụng Y học cổ truyền CTA (200m) | 182 Trần Cung - Đối diện Viện E (115m) |
| Công viên Nghĩa Đô (Nguyễn Văn Huyên) | Nghĩa Đô | 87.1 | Trường Tiểu học Nghĩa Tân (431m) | Bệnh viện Mắt Quốc tế Việt - Nga Hà Nội (468m) | Giữa nhà 181 Tô Hiệu (Đối diện Trung học cơ sở Nghĩa Tân) (304m) |
| Công viên Cầu Giấy | Cầu Giấy | 80.2 | Trường Tiểu học Archimedes Academy (453m) | Phòng khám Đa khoa Yên Hoà (1134m) | Công viên Cầu Giấy (305m) |
| Điểm trung chuyển xe buýt Cầu Giấy | Nghĩa Đô | 81.8 | Trường Tiểu học Cầu Giấy B (phân hiệu 1) (507m) | Phòng khám đa khoa Tâm Anh Cầu Giấy (1264m) | Đối diện Công viên Thủ Lệ - Đường Bưởi dưới (154m) |
| Big C Thăng Long (Trần Duy Hưng) | Yên Hòa | 87.1 | Trường Mầm non Yên Hòa - Phân hiệu 2 (565m) | Phòng khám Đa khoa Quốc tế Thu Cúc (356m) | 220 Trần Duy Hưng (221m) |

### 4.4. Nhận diện Vùng lõm Tiếp cận ưu tiên quy hoạch
Các cụm khu vực có chỉ số `CAI < 50` hoặc thiếu đồng thời từ 2 tiện ích vượt chuẩn QCVN 01:2021/BXD trở lên:

| Mã vùng | Phường | Diện tích (ha) | CAI TB | Thiếu hụt chính | Vĩ độ | Kinh độ |
| --- | --- | --- | --- | --- | --- | --- |
| VL_01 | Cầu Giấy | 12.0 | 42.1 | Trường học | 21.023555 | 105.781024 |
| VL_02 | Nghĩa Đô | 1.59 | 46.8 | Trạm xe buýt | 21.056043 | 105.789175 |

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
