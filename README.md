# Hệ thống đánh giá video quảng cáo thương hiệu AI

- **Trang trực tuyến:** https://phamvu65.github.io/branded-video-eval-system/?v=5
- **Cấu trúc 4 mục:**
  1. `Kiến trúc Eval`: tóm tắt, sơ đồ vector 6 vùng, bảng 3 tầng và kết quả thực nghiệm chính (`Hailuo 3 Max` tự vẽ hũ `0/4` đạt → `Hybrid` B-roll không chữ + khóa cảnh hũ thật `2/2` đạt).
  2. `Demo 15 video`: trình phát MP4 (`V01`–`V15`), kết quả đo Tầng 0 (FFmpeg, OpenCV, Windows OCR), bảng điểm Tầng 1 và prompt tạo nguyên văn kèm nút sao chép.
  3. `Kiểm định`: FPR (`0,0%`), Precision (`100%`), `α = 0,874`, `κ = 0,762`, Perturbation (`6/6`), thanh trượt ngưỡng Risk–Coverage và ranh giới giữa số đo trực tiếp với nhãn kịch bản.
  4. `Cải tiến Agent & Mã nguồn`: vòng lặp cải tiến thực nghiệm, Pareto **6 tầng** kiến trúc Agent, minh họa cổng CI/CD và cách chạy lại mã nguồn.

## Chạy lại cục bộ

```bash
python eval_engine/build_corpus.py
python eval_engine/run_eval.py
python -m http.server 8000
```
