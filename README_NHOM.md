# Gói dự án cho các thành viên

Giải nén toàn bộ thư mục `vietocr_research` ở vị trí bất kỳ trên Windows. Mở thư mục này bằng VS Code. Không chỉ gửi bốn file Python: chúng cần dữ liệu, checkpoint và các kết quả đi kèm.

## Đọc kết quả, không cần cài phần mềm

Mở `paper/Ban_thao_nghien_cuu_VietOCR.pdf` để đọc bài báo, `paper/all_metrics.csv` để xem số liệu và `paper/Ra_soat_nhan_scan.html` để rà soát 44 nhãn scan. PDF đã có sẵn.

## Chạy phân tích trên máy thành viên

Cài Python 3.11 từ python.org, mở PowerShell trong thư mục dự án, rồi chạy:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup_environment.ps1 -Mode analysis
powershell -NoProfile -ExecutionPolicy Bypass -File .\run_analysis.ps1
```

Bước cài cần Internet. Phân tích dùng kết quả lưu sẵn, không cần GPU, không train, không chạy inference. Kết quả mong đợi: `AUDIT PASSED 20 condition/model results`. Không cần cài môi trường nếu chỉ đọc PDF/CSV/HTML.

## Nếu cần chạy nhận dạng bằng checkpoint

Các script thực nghiệm hiện dùng CUDA và cần GPU NVIDIA, driver hỗ trợ CUDA 12.4. Cài môi trường đầy đủ:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup_environment.ps1 -Mode inference
.\.venv\Scripts\python.exe .\confirmatory_vietocr.py
.\.venv\Scripts\python.exe .\evaluate_research_real.py
```

Khi kết quả đã tồn tại, script sử dụng cache; các lệnh trên không ép nhận dạng lại. Không xóa cache hoặc chạy nhiều phiên cùng lúc để minh họa. Gói cài môi trường mới được chuẩn bị nhưng chưa cài thử trên máy thành viên; cấu hình môi trường gốc được lưu trong `environment_original.json`. Không có code train trong quy trình này.

## Nội dung gói

- Bốn script chính, `research_metrics.py`, script crop và đối chiếu nhãn scan.
- `dev`, `test`, `real`: ảnh và manifest; 200 ảnh dev, 800 ảnh test, 44 dòng scan được chọn từ 9 tài liệu.
- `models`: hai checkpoint pretrained, config với đường dẫn trọng số tương đối và hash.
- `results`: dự đoán từng ảnh, chỉ số và log lưu.
- Giao thức, lựa chọn sigma, kiểm tra dữ liệu và nguồn nhãn.
- `paper`: PDF, Markdown, JSON nội dung, bảng số liệu, biểu đồ và trang rà soát nhãn.
- `build_vietocr_paper_pdf.py`: dựng PDF từ `paper/paper_content.json`; cần reportlab và Pillow, Windows Times New Roman. Chỉnh Markdown không tự cập nhật PDF.
- `package_manifest.json`: danh sách và SHA256 các file được đóng gói.

## Phân công trước báo cáo

Mỗi người đọc hiểu một phần: dữ liệu; tiền xử lý và inference; chỉ số và phân tích kết quả. Đối chiếu ảnh/nhãn/dự đoán để hiểu số liệu. Rà soát nhãn scan trước khi coi phần này là kết quả đã kiểm chứng. Kết quả chính 89,50% là trên ảnh tổng hợp, không phải mọi ảnh thực tế.

Code và thực nghiệm có hỗ trợ từ Codex. Các thành viên cần tự đọc hiểu, kiểm tra và khai báo việc dùng AI theo quy định môn học.

ZIP không chứa môi trường Python cá nhân, cache Python hoặc bản code cũ trước migration. Các thành viên tạo môi trường riêng theo hướng dẫn. Trọng số OCR được cung cấp để sử dụng cho bài môn học; xem `models/SOURCES.md` và kiểm tra điều khoản nguồn trước khi phân phối công khai.
