# Hệ thống Eval cho Video Thương hiệu Sinh bằng AI (v2)

Demo tương tác và mã nguồn cho thử thách **Day 3 — Eval system for branded video**.

- **Trang trực tuyến:** https://phamvu65.github.io/branded-video-eval-system/?v=4
- **Ngôn ngữ:** Tiếng Việt, phông Times New Roman, sơ đồ vector 6 vùng (`assets/diagrams/eval_architecture.svg`).

## Phát hiện thực nghiệm & nâng cấp v2 (Lỗi chữ bao bì tiếng Việt)

Trong đợt thử nghiệm đầu với `Hailuo 3 Max` (480p, 15s), **cả 4/4 video AI tự vẽ lại hũ sản phẩm (`V04`–`V07`) đều không đạt chuẩn xuất bản** do lỗi chữ tiếng Việt nhỏ trên nhãn cong (`"THAN DOC THENE NHEIEN"`, `"THÈN TÂM PHÚC"`, `"Đối Tím"`). Bản v2 đã:
1. Bổ sung **cổng `Windows OCR` (`eval_engine/ocr_check.py`)** đọc trực tiếp chữ trên bao bì (sau khi che logo, tiêu đề và CTA tự ghép).
2. Chấm trượt trung thực toàn bộ `V04`–`V07` (`Auto-Reject`).
3. Sửa kiến trúc Agent sang **Hybrid Asset-Lock (`V01`, `V02`)**: tạo B-roll AI 15s **không chữ** + ghép cảnh/packshot hũ thật sắc nét từ `VD13.mp4`, đồng thời dời nút CTA `9:16` xuống góc dưới trái để không che nhãn sản phẩm.
4. Giữ `V03` (`vd7.mp4`) làm mốc đối chứng dương sắc nét, cùng `V08`–`V15` (ca biên, Hard Negative pháp lý/OCR và đủ 6 perturbation kỹ thuật).

- **Tổng credit Vita Dream đã dùng (`AN-Lab`):** `~27.784 / 30.000` credits (`20.116` đợt 1 + `7.668` cho 2 B-roll không chữ `G05`/`G06`).
- **Prompt đối chiếu:** Dưới **mỗi demo eval** trong Tab 2 đều có khối hiển thị prompt tạo nguyên văn, nguồn tham chiếu, model, chi phí credit và nút sao chép.

## Chạy lại cục bộ

```bash
python eval_engine/build_corpus.py
python eval_engine/run_eval.py
python -m http.server 8000
```
