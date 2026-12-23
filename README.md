# Hệ thống Eval cho Video Thương hiệu Sinh bằng AI

Demo tương tác và mã nguồn cho thử thách **Day 3 — Eval system for branded video**.

- **Trang trực tuyến:** https://phamvu65.github.io/branded-video-eval-system/
- **Ngôn ngữ:** Tiếng Việt, phông Times New Roman, sơ đồ vector 6 vùng (`assets/diagrams/eval_architecture.svg`).

## Bộ benchmark 12 video chuẩn 15 giây (Thiên Tâm Phúc · Gừng Dòi Tím)

- **4 video 15s tạo thật trên Vita Dream (`AN-Lab`, model `Hailuo 3 Max`, `480p`):**
  - `V01`: Cozy Trà Gừng 15s (`ref_vd14_cozy.jpg`, `4.638,16` cr)
  - `V02`: Macro Mở Hũ 15s (`ref_vd13_openjar.jpg`, `4.513,83` cr — phát hiện audio gốc `-57,9 dB` quá nhỏ)
  - `V03`: Hộp Quà Biếu 16:9 15s (`ref_vd4_giftbox.jpg`, `6.032,65` cr — audio gốc `-56,9 dB` quá nhỏ)
  - `V04`: T2V Off-Brand Neon 15s (không gắn ảnh tham chiếu, `3.832,66` cr — mất nhận diện & lệch màu `ΔE`)
- **1 video 4s tạo thật trên Vita Dream (`Veo 3.1 Lite`, `720p`, `1.099` cr):**
  - `V10`: Kiểm thử cắt cụt thời lượng `4,0s` so với chuẩn `15s` + vỡ tiếng `0 dB`
- **2 clip gốc từ thư mục `Viên ngậm gừng` (xử lý cục bộ, không tải lên Dream):**
  - `V11`: `VD31.mp4` (`14–29s`) — có mặt người trực diện chưa có consent
  - `V12`: `VD18.mp4` (`0–15s`) — Hard Negative #2 (nhãn AI sai chữ `"THẢO NỘC THIÊN 1OUÈN"`, `"GỤC NỌNG"`)
- **5 biến thể cài lỗi / ca biên (trên nền clip Dream 15s):**
  - `V05` (ca biên nhấp nháy sáng + bất đồng Judge → `Human Review`), `V06` (Hard Negative #1: bịa công dụng y tế cấm & thiếu CTA), `V07` (logo mờ giữa video `5–10,5s`), `V08` (CTA lấn vùng bị UI TikTok/Reels che), `V09` (mất tiếng `-91 dB`).
- **Tổng credit Vita Dream đã dùng:** `~20.116 / 30.000` credits.
- **Prompt đối chiếu:** Dưới mỗi video trong Tab 2 (`Demo Eval Trực tiếp`) đều có hộp hiển thị **prompt tạo nguyên văn**, nguồn tham chiếu, model, chi phí credit và nút sao chép.

## Chạy lại cục bộ

```bash
python eval_engine/build_corpus.py
python eval_engine/run_eval.py
python -m http.server 8000
```
