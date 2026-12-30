# FinScope Web — Vietnam Banking & Risk Analytics Workbench

Bộ mã nguồn hoàn chỉnh chạy trực tiếp trên **MacBook** (mở file trực tiếp hoặc qua local server) và tự động cập nhật bản tin lúc **06:30 sáng hàng ngày** qua GitHub Actions + GitHub Pages.

## 1. Cấu trúc thư mục
- `index.html`: Giao diện Web chính (tự động đọc `data/latest.json`, có bộ lọc chủ đề, tìm kiếm từ khóa, lưu ghi chú tự học vào `localStorage` và cơ chế dự phòng SVG chống vỡ ảnh).
- `data/latest.json` & `data/2026-12-29.json`: Dữ liệu bản tin chuẩn hóa tách bạch **Dữ kiện đã xác minh** và **Phân tích AI**.
- `data/archive_index.json`: Danh mục lưu trữ các bản tin theo ngày.
- `scripts/build_daily_feed.py`: Script Python quét RSS báo chí tài chính, kiểm tra ảnh `og:image` và dùng Gemini API (Structured Output) tạo bản tin mỗi sáng.
- `.github/workflows/daily_brief.yml`: Lịch chạy tự động hàng ngày trên GitHub Actions.

## 2. Cách mở ngay trên MacBook
- **Cách 1 (Mở trực tiếp):** Giải nén thư mục `finscope_web`, nhấp đúp vào `index.html` để mở bằng Safari hoặc Chrome.
- **Cách 2 (Chạy với đầy đủ tính năng đọc file JSON động):** Mở Terminal trên MacBook tại thư mục `finscope_web` và chạy:
  ```bash
  python3 -m http.server 8080
  ```
  Sau đó mở trình duyệt truy cập: `http://localhost:8080`

## 3. Tự động cập nhật 06:30 sáng mỗi ngày (Miễn phí)
1. Tạo repository mới trên GitHub (ví dụ: `finscope-daily`) và đẩy toàn bộ thư mục `finscope_web` lên.
2. Vào **Settings → Secrets and variables → Actions**, thêm secret tên `GEMINI_API_KEY` (lấy miễn phí tại Google AI Studio).
3. Vào **Settings → Pages**, chọn Source là `Deploy from a branch` → Branch `main` / `/ (root)`.
4. Truy cập link GitHub Pages trên Safari của MacBook (và có thể bấm *Add to Home Screen* trên iPhone để dùng như App độc lập).
