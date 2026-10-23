# Release checklist

## Quality

- [x] Ruff pass.
- [x] mypy strict pass.
- [x] pytest pass.
- [x] Production scan/export verification pass.
- [x] Input SHA-256 không đổi sau export test.

## Windows package

- [x] PyInstaller `--onedir` build thành công.
- [x] Packaged EXE `--smoke-test` exit code 0.
- [ ] Mở UI và hoàn thành scan → edit → export thủ công trên máy Windows sạch.
- [x] ZIP release có SHA-256 được ghi lại.
- [ ] Kiểm tra antivirus/EDR nội bộ.
- [ ] Ký số EXE nếu công ty cung cấp certificate.

## Functional acceptance

- [x] Đủ 9 network được nhận diện.
- [x] Mixed values không bị tự ghi đè.
- [x] Direct HTML, single-HTML ZIP, Tiktok và Vungle export đúng.
- [x] Vungle media và unknown entries được giữ nguyên.
- [x] Verification failure/cancel không tạo output cuối.
- [x] Không ghi đè input hoặc output đã tồn tại.
- [x] Batch giữ relative tree và chỉ sửa network `READY`.
- [x] Batch cô lập ZIP lỗi và tiếp tục xử lý ZIP hợp lệ.
- [x] Batch cancel không commit candidate chưa verify.

## Artifact hiện tại

- Version: `0.2.0`.
- Release ZIP: `dist\ChangeLinkTool_0.2.0_windows_x64.zip`.
- Size: `47,310,171` bytes.
- SHA-256: `E84BF922527B9A4E9FD463D4207F2D1F57B4B468628253D333199D3DA4D03A32`.
