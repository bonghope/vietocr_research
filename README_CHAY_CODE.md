# Chạy dự án sau khi chuyển sang ổ D

Code và dữ liệu hiện nằm chung trong thư mục này. Các script tìm dữ liệu theo vị trí file, không phụ thuộc thư mục terminal đang đứng. Hai checkpoint pretrained nằm trong `models`; nhãn nguồn để tái tạo ảnh nằm trong `vietocr_news` và `vietocr_controlled_print`. Bản code trước khi sửa được giữ trong `code_backup_before_migration`.

## Lệnh cần dùng trước buổi báo cáo

```powershell
Set-Location 'D:\vietocr_research'
powershell -NoProfile -ExecutionPolicy Bypass -File .\run_analysis.ps1
```

Lệnh này đọc kết quả đã lưu, kiểm tra 20 bộ kết quả, tính lại bảng và biểu đồ trong `paper`. Không train, không chạy nhận dạng lại. Wrapper ưu tiên `.venv` trong dự án; nếu chưa có, dùng môi trường Python đã có trên ổ C. Dữ liệu và code đã chuyển sang D, môi trường Python hiện vẫn ở C; đừng xóa môi trường này khi chưa cài môi trường thay thế.

## Nếu chỉ cần phân tích trên máy khác

```powershell
Set-Location 'D:\vietocr_research'
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\requirements-analysis.txt
.\.venv\Scripts\python.exe .\analyze_vietocr_research.py
```

Môi trường tối thiểu này chỉ chạy phân tích. Inference còn cần PyTorch, torchvision, VietOCR, Pillow và einops; máy hiện tại đã có chúng trong môi trường ở C.

## Vai trò các script

- `prepare_confirmatory_data.py`: dựng lại ảnh từ nguồn nhãn, kiểm tra font và chia dev/test. Không cần chạy khi dữ liệu đã có; nó ghi lại ảnh và manifest.
- `confirmatory_vietocr.py`: chọn sigma trên dev và chạy hai mô hình trên test. Dùng kết quả cache nếu đã có; không cần chạy trước báo cáo.
- `evaluate_research_real.py`: chạy đánh giá scan với sigma cố định; không cần chạy khi kết quả đã có.
- `analyze_vietocr_research.py`: tính lại chỉ số từ từng nhãn/dự đoán, bootstrap theo nhóm, phân tích lỗi, tạo Markdown/JSON/CSV/biểu đồ. Không tạo lại PDF.
- `research_metrics.py`: hàm chuẩn hóa văn bản và tính chỉ số, độc lập với code TrOCR cũ.

Nếu đổi nhãn hoặc xử lý ảnh, phải tạo lại dự đoán liên quan thay vì chỉ chạy phân tích. Các file kết quả hiện có được lưu để tái lập thực nghiệm ban đầu. Không xóa kết quả để ép chạy lại khi chưa có lý do.

PDF trong `paper` giữ bản đã kiểm tra trước đó. Các con số hiện tại không thay đổi khi chuyển thư mục. Nhãn của 44 ảnh scan vẫn cần tác giả rà soát độc lập.
