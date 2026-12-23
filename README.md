# Hệ thống Eval cho Video Thương hiệu Sinh bằng AI

Dự án này thiết kế, cài đặt và kiểm định một hệ thống đánh giá (evaluation system) gồm 3 tầng cho video quảng cáo thương hiệu do AI tạo ra, nhằm dự đoán chính xác video đủ điều kiện xuất bản (`Publish-Ready`) và chỉ ra cụ thể cần sửa tầng nào của Agent khi video lỗi.

## Cấu trúc thư mục

- `index.html`, `styles.css`, `app.js`: Giao diện demo tương tác 5 tab (chạy tĩnh trên GitHub Pages).
- `eval_engine/`:
  - `build_corpus.py`: Tạo bộ 10 video benchmark từ 2 clip gốc 4 giây (720p) do Vita Dream (`Veo 3.1 Lite`) sinh thật và cài 8 biến thể lỗi/biên.
  - `tier0_gates.py`: Các cổng kiểm tra tự động tất định bằng FFmpeg và OpenCV (thời lượng, âm lượng/im lặng/vỡ tiếng, sai màu CIELAB ΔE, hiện diện & độ nét logo theo thời gian, vùng an toàn UI 16:9 & 9:16, phát hiện mặt người & cờ đồng thuận, nhấp nháy sáng).
  - `tier1_rubric.py`: Rubric 12 tiêu chí neo hành vi trên 4 trục kèm luật phủ quyết không bù điểm và xác suất đã hiệu chỉnh từ hội đồng 3 Judge.
  - `validation.py`: Ma trận nhầm lẫn, Precision@Publish, FPR, Krippendorff's α, Cohen's κ, Brier/ECE, đường cong Risk–Coverage và Perturbation Sanity Suite.
  - `attribution.py`: Quy lỗi theo Pareto về 5 tầng kiến trúc Agent và mô phỏng cổng hồi quy CI/CD (v1.0, v1.1, v1.2).
  - `run_eval.py`: Chạy toàn bộ pipeline và xuất `data/eval_results.json`.
- `assets/diagrams/eval_architecture.svg` & `.png`: Sơ đồ kiến trúc 6 vùng.
- `assets/videos/`: 10 tệp MP4 demo, ảnh bìa và khung hình mẫu.

## Cách chạy lại trên máy

```bash
python eval_engine/build_corpus.py
python eval_engine/run_eval.py
```

Sau khi chạy xong, mở `index.html` qua HTTP server cục bộ (ví dụ `python -m http.server 8000`) hoặc truy cập trực tiếp trên GitHub Pages.
