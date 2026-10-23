# ChangeLink Tool

Ứng dụng desktop Windows để đọc và chỉnh metadata/logo trong một hoặc nhiều Luna paid-network bundle.

## Trạng thái

- Phase 0: contract và policy MVP đã chốt; Facebook/Tiktok đã được kiểm chứng.
- Phase 1: project skeleton và quality gate.
- Phase 2: safe ZIP validation, recursive inventory và network discovery.
- Phase 3: adapter/locator cho đủ bốn packaging kind và 9 network.
- Phase 4: UTF-8 HTML codec, scoped Luna config parser/editor và post-edit verification.
- Phase 5: exact preloader logo parser/editor, strict PNG/JPEG validation và limits.
- Phase 6: metadata scan từng network, progress/cancel, fingerprint và common/mixed aggregation.
- Phase 7: transactional export, nested ZIP rebuild, verifier và atomic commit.
- Phase 8: UI desktop đầy đủ với worker/progress/cancel và mixed-value workflow.
- Phase 9: Windows `--onedir` package, smoke test và release ZIP.
- Batch Folder 0.2: sửa hàng loạt bundle ZIP trong một cây thư mục, giữ cấu trúc tương đối và cô lập lỗi theo bundle.

## Chạy bản đóng gói

Mở:

```text
dist\ChangeLinkTool\ChangeLinkTool.exe
```

Hoặc giải nén `dist\ChangeLinkTool_0.2.0_windows_x64.zip` rồi chạy EXE bên trong folder `ChangeLinkTool`.

Luồng sử dụng:

1. Chọn bundle ZIP.
2. Kiểm tra trạng thái từng network và chọn network cần sửa.
3. Bật `Apply` cho từng field cần thay đổi.
4. Chọn logo mới nếu cần.
5. Bấm `Save & Export`, chọn một tên ZIP chưa tồn tại.
6. Chỉ sử dụng output khi tool báo export và verification thành công.

Luồng batch:

1. Bấm `Mở Batch Folder Tool`.
2. Chọn folder B; tool tìm các file `.zip` trực tiếp hoặc trong thư mục con.
3. Kiểm tra output folder mới. Output không được nằm trong input và không được tồn tại sẵn.
4. Bật `Apply` cho Game name, iOS link, Android link và/hoặc chọn logo.
5. Bấm `Batch Export`. Mọi network `READY` trong từng bundle sẽ nhận cùng bộ giá trị.
6. Xem kết quả riêng của từng bundle. Bundle lỗi không tạo output và không chặn bundle khác.

Batch không sửa input. Cấu trúc đường dẫn tương đối được giữ trong output folder; ví dụ
`B\group\game.zip` trở thành `B_changed\group\game.zip`.

## Môi trường phát triển

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest
python -m ruff check .
python -m mypy
```

Hoặc chạy toàn bộ quality gate:

```powershell
.\scripts\quality.ps1
```

Core không import PySide6. UI chỉ được import khi chạy entry point desktop.

## Giới hạn an toàn mặc định

- Tối đa 10.000 entry cho mỗi archive.
- Tối đa 256 MiB cho một entry.
- Tối đa 1 GiB tổng dung lượng giải nén qua toàn cây archive.
- Compression ratio tối đa 200:1.
- Chỉ cho phép outer ZIP và một cấp ZIP con.
- Từ chối path traversal, path mơ hồ trên Windows, symlink và archive mã hóa.
