# Troubleshooting

## Tool báo ZIP không an toàn

Bundle có path traversal, entry trùng theo Windows, symlink, CRC lỗi, nesting quá sâu hoặc vượt resource limit. Không nên bỏ qua lỗi; cần build lại từ nguồn đáng tin cậy.

## Network ở trạng thái ERROR

Xem cột Message. Các nguyên nhân thường gặp là artifact không đúng contract, thiếu một trong ba config key, logo không hợp lệ hoặc nhiều HTML mơ hồ.

## Save & Export không hoạt động

- Chọn ít nhất một network `READY`.
- Bật Apply cho ít nhất một field.
- Link phải là HTTPS trên đúng host store.
- Output phải là `.zip`, khác input và chưa tồn tại.

## Antivirus chặn EXE

Bản PyInstaller nội bộ chưa ký số có thể bị cảnh báo. Dùng checksum release, gửi kiểm tra EDR và ký số bằng certificate công ty trước khi phân phối rộng.

## Cần log hỗ trợ

Không gửi file HTML hoặc base64 logo nếu không cần. Gửi thông báo lỗi, tên network, checksum bundle và phiên bản tool.
