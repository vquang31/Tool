# Batch Folder 0.2 verification

Ngày kiểm chứng: 2026-08-27.

## Functional verification

- Tìm `.zip` trực tiếp hoặc đệ quy, không phân biệt hoa thường và sort ổn định.
- Hai bundle hợp lệ trong hai cấp folder được sửa và scan lại thành công.
- Relative path được giữ nguyên trong output tree.
- SHA-256 của mọi input không đổi.
- ZIP hỏng không tạo output và không chặn ZIP hợp lệ tiếp theo.
- Invalid edit/output path bị từ chối trước khi tạo output.
- Cancel trước bundle đầu tiên không tạo candidate output.
- Mọi network `READY` nhận cùng Game name, iOS link, Android link và/hoặc Logo.

## Quality gate

- Pytest: 102 passed, gồm 9 batch integration tests.
- Ruff: pass.
- mypy strict: pass trên 34 source/test files.
- Source offscreen smoke-test: exit code 0.
- Packaged EXE smoke-test khởi tạo single và batch windows: exit code 0.

## Windows artifact

- Version: `0.2.0`.
- PyInstaller 6.12.0 `--onedir`, Python 3.12.13, PySide6 6.8.2.1.
- Release ZIP: `dist\ChangeLinkTool_0.2.0_windows_x64.zip`.
- Size: `47,310,171` bytes.
- SHA-256: `E84BF922527B9A4E9FD463D4207F2D1F57B4B468628253D333199D3DA4D03A32`.

External gates giữ nguyên: UAT tương tác trên máy Windows sạch, antivirus/EDR approval và code signing bằng certificate công ty.
