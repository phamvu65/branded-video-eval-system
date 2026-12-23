# Hệ thống đánh giá video quảng cáo thương hiệu AI

- **Trang trực tuyến:** https://phamvu65.github.io/branded-video-eval-system/?v=6
- **Cấu trúc 4 mục:**
  1. `1. Kiến trúc Eval`: tóm tắt, sơ đồ 6 vùng, luồng xử lý 4 bước (6 cổng cứng + 2 cảnh báo mềm + luật phủ quyết) và kết quả thực nghiệm (`Hailuo 3 Max` tự vẽ hũ `0/4` đạt → ghép cảnh AI không chữ với cảnh/ảnh hũ gốc `2/2` đạt).
  2. `2. Demo 15 video`: trình phát MP4 có giọng đọc tiếng Việt (gTTS) + nhạc nền dịu (`V12` cố tình im lặng, `V13` cố tình vỡ tiếng), số đo Tầng 0, OCR bao bì, bảng điểm Tầng 1, cách tạo video dễ hiểu và prompt tạo kèm nút sao chép.
  3. `3. Kiểm định`: giải thích 5 bước kiểm chứng (`α`, `κ`, `FPR/Precision`, `Brier/ECE`, `6 lỗi cài sẵn & ca bẫy`), thanh kéo ngưỡng Risk–Coverage và ranh giới rõ giữa số đo trực tiếp với nhãn kịch bản.
  4. `4. Cải tiến Agent & Mã nguồn`: vòng lặp cải tiến thực nghiệm (`Đợt 1: 0/4 → Đợt 2: 2/2`), Pareto 6 tầng Agent, minh họa cổng CI/CD và mã nguồn chạy lại.

## Chạy lại cục bộ

```bash
python eval_engine/build_corpus.py
python eval_engine/add_voice_audio.py
python eval_engine/run_eval.py
python -m http.server 8000
```
