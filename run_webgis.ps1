# Khởi chạy trọn bộ WebGIS (FastAPI Backend + React MapLibre 3D Frontend) trên cổng 8000
Write-Host "Khoi chay Cau Giay WebGIS (React + MapLibre GL JS 3D + FastAPI) tai http://127.0.0.1:8000 ..." -ForegroundColor Cyan
& "$PSScriptRoot\.venv\Scripts\uvicorn.exe" backend.api:app --host 127.0.0.1 --port 8000
