# Hệ thống đánh giá video quảng cáo thương hiệu AI

- **Trang trực tuyến:** https://phamvu65.github.io/branded-video-eval-system/?v=7
- **Cấu trúc 4 mục:**
  1. `1. Kiến trúc Eval`: 4 nhóm lỗi đặc thù & lý do bỏ điểm trung bình cộng, sơ đồ 6 vùng kèm giải thích từng vùng, phân tích sâu 3 tầng (Tầng 0 cứng/mềm + quét đa mốc + che overlay OCR, Tầng 1 12 tiêu chí nhị phân & 3 Judge & phủ quyết, Tầng 2 rẽ nhánh), bảng ánh xạ lỗi về 6 tầng Agent, và giới hạn thiết kế khi nâng lên sản xuất.
  2. `2. Demo 15 video`: trình phát MP4 có giọng đọc tiếng Việt (gTTS) + nhạc nền dịu (`V12` cố tình im lặng, `V13` cố tình vỡ tiếng), số đo Tầng 0, OCR bao bì, bảng điểm Tầng 1, cách tạo video dễ hiểu và prompt tạo kèm nút sao chép.
  3. `3. Kiểm định`: giải thích 5 bước kiểm chứng (`α`, `κ`, `FPR/Precision`, `Brier/ECE`, `6 lỗi cài sẵn & ca bẫy`), thanh kéo ngưỡng tương tác và ma trận nhầm lẫn (đã bỏ biểu đồ Risk–Coverage phẳng).
  4. `4. Cải tiến Agent & Mã nguồn`: vòng lặp cải tiến thực nghiệm (`Đợt 1: 0/4 → Đợt 2: 2/2`), Pareto 6 tầng Agent, minh họa cổng CI/CD và mã nguồn chạy lại.

## Chạy lại cục bộ

```bash
python eval_engine/build_corpus.py
python eval_engine/add_voice_audio.py
python eval_engine/run_eval.py
python -m http.server 8000
```
