# Phase 7–9 verification

Ngày kiểm chứng: 2026-08-24.

## Phase 7 – Export transaction

- `EditRequest` tách Apply khỏi value cho game name, hai store link và logo.
- Chỉ network `READY` được chọn.
- Validate HTTPS/store host và logo trước khi tạo workspace.
- Rebuild direct HTML hoặc đúng inner HTML; giữ sibling entry, Vungle media, archive comment và logical metadata.
- Scan lại candidate, kiểm tra expected metadata/logo và network/artifact structure.
- So SHA-256 của mọi logical entry không được phép đổi.
- Cho phép canonical external file mode do Python `zipfile` bắt buộc thêm cho entry Windows có attribute bằng 0; content và mọi metadata có ý nghĩa khác vẫn phải giống.
- Verification/cancel thất bại không tạo output cuối.
- Commit cùng volume bằng atomic rename và từ chối output đã tồn tại.

Production verification đã sửa tạm thời Facebook, Tiktok và Vungle, sau đó scan lại đủ 9 network. Unity không chọn giữ nguyên. Output nằm trong temporary directory và đã được dọn; input SHA-256 không đổi:

`5F8B8B6B9F7153A37A2EEFF685C93513E4305BA5C52BF08498983B0F22225DFA`

## Phase 8 – Desktop UI

- Chọn input/output bằng native dialog.
- Bảng 9 network có Apply, status, game name, artifact và message.
- Common/mixed/unavailable fields; thay đổi selection không ghi đè field đang Apply.
- Logo preview và validation trước worker export.
- Scan/export chạy qua `QThreadPool`; progress và cancellation an toàn.
- Result dialog hiển thị output, selected networks, SHA-256 và nút mở folder.
- Lưu window geometry và thư mục gần nhất, không lưu HTML/base64.

Offscreen UI verification đã load production scan: 9 rows, 9 selected, common game name đúng và Export enabled.

## Phase 9 – Windows package

- Python 3.12.13.
- PySide6 6.8.2.1.
- PyInstaller 6.12.0 `--onedir`, windowed executable và version resource 0.1.0.
- Packaged `ChangeLinkTool.exe --smoke-test`: exit code 0.
- Release ZIP: `dist\ChangeLinkTool_0.1.0_windows_x64.zip`.
- Size: 46,346,431 bytes.
- SHA-256: `6A1454C09496F6C6FE254CEBFD9D84C6EF19B194A01A0CDB82DB7B10102EDFE9`.

External release gates chưa thể tự thực hiện trong workspace: UAT tương tác trên máy sạch, antivirus/EDR approval và code signing bằng certificate công ty.
