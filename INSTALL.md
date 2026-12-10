# Hướng dẫn Cài đặt & Vận hành — Hệ thống WebGIS 3D Khu vực Cầu Giấy

Tài liệu này hướng dẫn chi tiết cách cài đặt từ đầu, build giao diện React 3D, chạy ứng dụng WebGIS, chạy bộ kiểm thử tự động (`pytest`) và tái lập toàn bộ pipeline dữ liệu GIS trên **Windows** (ưu tiên) và **macOS/Linux**.

---

## 1. Yêu cầu Hệ thống (Prerequisites)

- **Hệ điều hành:** Windows 10/11 (64-bit), macOS hoặc Linux.
- **Python:** Phiên bản **3.11 hoặc 3.12** (khuyến nghị cài bằng `uv` hoặc từ [python.org](https://www.python.org/downloads/)).
- **Node.js:** Phiên bản **20 LTS hoặc 22 LTS** (tải từ [nodejs.org](https://nodejs.org/)).
- **Git:** Dùng để clone mã nguồn (hoặc dùng **GitHub Desktop**).
- **Kết nối Internet:** Cần để tải thư viện lúc cài đặt và tải lớp bản đồ nền Vector 3D (*OpenFreeMap* / *Esri World Imagery*). Toàn bộ dữ liệu GIS phân tích (`cau_giay_gis.gpkg`, mạng đường `roads_walk.graphml`, `roads_drive.graphml`) đã được đóng gói sẵn trong repo để chạy ngay sau khi cài thư viện.

---

## 2. Tải Mã nguồn (Clone Repository)

### Cách 1: Bằng Git CLI
```powershell
git clone https://github.com/<ten-tai-khoan>/cau-giay-webgis-3d.git
cd cau-giay-webgis-3d
```

### Cách 2: Bằng GitHub Desktop
1. Mở **GitHub Desktop** → **File** → **Clone repository...**
2. Dán đường dẫn repository và chọn thư mục lưu trên máy → nhấn **Clone**.

---

## 3. Cài đặt Môi trường Python Backend & Thư viện GIS

Mở **PowerShell** (trên Windows) hoặc **Terminal** (macOS/Linux) tại thư mục gốc của dự án:

### Cách A (Khuyên dùng — Nhanh gấp 10 lần bằng `uv`, không cần quyền Admin)
```powershell
# 1. Cài đặt công cụ quản lý Python uv (chỉ làm 1 lần trên máy)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# 2. Tạo môi trường ảo Python 3.12 và cài toàn bộ thư viện GIS + FastAPI
& "$env:USERPROFILE\.local\bin\uv.exe" venv --python 3.12 .venv
& "$env:USERPROFILE\.local\bin\uv.exe" pip install --python .venv\Scripts\python.exe -r requirements.txt
```

### Cách B (Dùng `python` và `pip` truyền thống nếu máy đã cài sẵn Python 3.11/3.12)
```powershell
# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
```

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## 4. Cài đặt & Build Giao diện React + MapLibre GL JS 3D

Chuyển vào thư mục `frontend/`, cài các gói npm và build bản production tĩnh (`frontend/dist/` để FastAPI tự động phục vụ trên cùng một cổng `8000`):

```powershell
cd frontend
npm.cmd install
npm.cmd run build
cd ..
```

> **Lưu ý trên Windows PowerShell:** Nếu lệnh `npm` báo lỗi *ExecutionPolicy*, hãy dùng `npm.cmd` như trên (hoặc chạy trong Command Prompt `cmd.exe`).

---

## 5. Khởi chạy Ứng dụng WebGIS

### Cách 1: Chạy 1 lệnh duy nhất (Production — Khuyên dùng khi Demo / Bảo vệ)
```powershell
# Windows PowerShell (cách nhanh nhất)
.\run_webgis.ps1

# Hoặc chạy trực tiếp Uvicorn (Windows)
.\.venv\Scripts\uvicorn.exe backend.api:app --host 127.0.0.1 --port 8000

# macOS / Linux
.venv/bin/uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

Đợi khoảng **15 giây** cho máy chủ nạp CSDL GeoPackage và 2 đồ thị mạng đường (`walk` + `drive`) vào RAM. Khi thấy dòng:
```text
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000
```
Hãy mở trình duyệt (Chrome / Edge) và truy cập: **http://127.0.0.1:8000**

### Cách 2: Chế độ Phát triển (Hot-Reload Frontend + Backend riêng)
- **Terminal 1 (FastAPI Backend trên cổng 8000):**
  ```powershell
  .\.venv\Scripts\uvicorn.exe backend.api:app --reload --host 127.0.0.1 --port 8000
  ```
- **Terminal 2 (Vite React Dev Server trên cổng 5173 — tự proxy `/api` sang 8000):**
  ```powershell
  cd frontend
  npm.cmd run dev
  ```
  Mở trình duyệt tại **http://127.0.0.1:5173**.

---

## 6. Kiểm thử Tự động & Tái lập Toàn bộ Pipeline Dữ liệu

### Chạy 13 bài kiểm thử tự động (GIS Integrity + FastAPI Live Routing)
```powershell
.\.venv\Scripts\pytest.exe -v
```
Kết quả chuẩn: **`13 passed`** (kiểm tra hệ quy chiếu `EPSG:32648`, cấu trúc 3NF, bất đẳng thức `dist_net >= dist_euc`, Buffer vs Isochrone, giới hạn CAI và tìm đường thực tế tại Trường ĐH Điện Lực).

### Chạy lại toàn bộ Pipeline GIS từ dữ liệu gốc (Tùy chọn)
Chỉ cần chạy khi bạn muốn tải lại dữ liệu OpenStreetMap mới nhất, thay đổi ngưỡng QCVN / trọng số trong `src/config.py`, hoặc xuất lại 6 bản đồ 300 DPI + báo cáo:
```powershell
# Chạy trọn bộ Bước 1 -> Bước 5 (lần đầu sẽ tự tải Geofabrik Vietnam PBF ~320 MB nếu chưa có cache)
.\.venv\Scripts\python.exe run_pipeline.py

# Xuất lại tệp Word hướng dẫn demo (.docx)
.\.venv\Scripts\python.exe -m src.06_export_demo_guide_docx

# Xuất lại bộ 12 Slide thuyết trình PDF (.pdf)
.\.venv\Scripts\python.exe -m src.07_export_presentation_pdf
```

---

## 7. Xử lý Sự cố Thường gặp (Troubleshooting)

| Sự cố | Nguyên nhân | Cách khắc phục |
| :--- | :--- | :--- |
| **`npm.ps1 cannot be loaded` trên PowerShell** | Chính sách bảo mật Windows chặn script `.ps1` | Dùng `npm.cmd install` và `npm.cmd run build` thay cho `npm`, hoặc chạy `.\.venv\Scripts\uvicorn.exe backend.api:app --port 8000` thay cho `.\run_webgis.ps1`. |
| **Báo lỗi `Address already in use` cổng `8000`** | Một tiến trình cũ đang chiếm cổng 8000 | Đổi sang cổng khác: `.\.venv\Scripts\uvicorn.exe backend.api:app --port 8001` rồi mở `http://127.0.0.1:8001`. |
| **Mở `http://127.0.0.1:8000` báo JSON / không thấy Web** | Chưa chạy bước build giao diện React | Chạy `cd frontend; npm.cmd run build` để tạo thư mục `frontend/dist/`, sau đó khởi động lại Uvicorn. |
| **Trang trắng / lỗi kết nối lúc vừa bật server** | FastAPI cần ~15 giây đầu để nạp 2 đồ thị mạng đường | Đợi thấy dòng `Application startup complete.` trong terminal rồi nhấn `Ctrl + F5` trên trình duyệt. |
| **Phòng thuyết trình không có Internet** | Nền Vector Tiles OpenFreeMap cần Internet để tải | Dữ liệu GIS vẫn hoạt động nội bộ; có thể dùng ngay 6 bản đồ tĩnh 300 DPI trong `outputs/maps/`, Slide PDF tại `report/Slide_Thuyet_Trinh_CauGiay_WebGIS_3D.pdf` và Notebook demo. |
