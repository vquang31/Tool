# ChangeLink Tool - Kế hoạch Batch Folder

## 1. Mục tiêu

Mở rộng ứng dụng để người dùng chọn một folder B chứa nhiều Luna paid-network bundle ZIP A,
sau đó áp dụng hàng loạt Game name, iOS link, Android link và Logo cho toàn bộ network có trạng
thái `READY` trong từng bundle.

Batch dùng lại scanner, editor, transactional ZIP rebuild và verifier của tool single-bundle.
Không có đường sửa ZIP thứ hai hoặc cơ chế bỏ qua verification.

## 2. Contract đã chốt

- Input là một folder; mặc định tìm `.zip` đệ quy và cho phép tắt tìm thư mục con.
- ZIP được sắp xếp ổn định theo relative path, không phân biệt hoa thường.
- Mỗi ZIP được xem là một bundle độc lập; ZIP không đúng contract được báo lỗi riêng.
- Cùng một bộ field có `Apply` rõ ràng được dùng cho mọi bundle.
- Trong mỗi bundle, mọi network `READY` được chọn; network lỗi/không hỗ trợ không bị sửa.
- Output là folder mới, không tồn tại trước, không trùng hoặc nằm bên trong input.
- Output giữ relative path và tên ZIP: `B/x/a.zip` -> `B_changed/x/a.zip`.
- Input không bị ghi đè. Mỗi output ZIP chỉ được commit sau khi scan verification thành công.
- Batch là best-effort có cô lập lỗi: một bundle fail không rollback các bundle đã pass.
- Cancel dừng trước commit kế tiếp; output đã verify/commit trước đó vẫn hợp lệ.

## 3. Kiến trúc

### Domain

- `BatchEditRequest`: bốn field edit dùng chung.
- `BatchBundleResult`: input/output, success, network đã sửa và thông báo.
- `BatchExportResult`: tổng discovered/success/failure/cancelled.

### Application

- `discover_bundle_zips`: validate folder, tìm file ZIP, bỏ symlink và sort ổn định.
- `export_batch`: validate path/edit trước khi tạo output, scan từng ZIP, chọn network `READY`,
  gọi `export_bundle`, thu kết quả và tiếp tục khi một bundle lỗi.
- Progress gồm số bundle hoàn tất, tổng số, relative path và stage.

### UI

- Tool single-bundle có nút mở `Batch Folder Tool`.
- Batch window có input folder, output folder mới, tùy chọn recursive, danh sách ZIP, bốn field
  Apply, logo preview, progress/cancel và bảng kết quả.
- Công việc scan/export chạy bằng `QThreadPool`; UI thread chỉ nhận DTO/progress signal.

## 4. Các bước triển khai

| Giai đoạn | Công việc | Trạng thái |
|---|---|---|
| B1 | Chốt contract discovery, output, failure isolation và cancellation | Hoàn thành |
| B2 | Thêm domain model và application service batch | Hoàn thành |
| B3 | Tái sử dụng validation/transaction/verifier single-bundle | Hoàn thành |
| B4 | Thêm Batch Folder UI và worker nền | Hoàn thành |
| B5 | Test discovery, multi-bundle, nested tree, input hash, lỗi và cancel | Hoàn thành |
| B6 | Quality gate, build Windows 0.2.0 và smoke-test | Hoàn thành |

## 5. Test và acceptance

- Nhiều bundle hợp lệ được xuất đủ, đúng relative path và scan lại đúng field mới.
- SHA-256 mọi input không đổi.
- ZIP hỏng không có output; bundle hợp lệ sau nó vẫn được xử lý.
- Không có field Apply, URL sai, output tồn tại/nằm trong input đều fail trước mutation.
- Cancel không để lại candidate ZIP chưa verify.
- Pytest, Ruff, mypy strict và packaged EXE smoke-test phải pass.

## 6. Giới hạn có chủ đích

- Không sửa in-place và không merge output vào folder có sẵn.
- Không áp dụng bộ giá trị khác nhau cho từng bundle trong cùng một run.
- Không tự đoán network bị lỗi; chỉ sửa network `READY`.
- Batch result là per-bundle transaction, không phải một transaction nguyên folder.
