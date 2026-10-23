# Phase 5–6 verification

Ngày kiểm chứng: 2026-08-24.

## Phase 5 – Preloader logo

Đã triển khai:

- HTML start-tag scanner bỏ qua nội dung raw của `script`/`style` và HTML comment.
- Tìm đúng một `img` có `id="asset/preloader/icon"`, không phụ thuộc thứ tự/casing attribute.
- Yêu cầu đúng một `src` và strict base64 data URI.
- Chỉ chấp nhận PNG/JPEG; `image/jpg` được chuẩn hóa thành `image/jpeg`.
- PNG: kiểm tra signature, thứ tự/chunk bắt buộc, CRC, dimensions và trailing bytes.
- JPEG: kiểm tra SOI/EOI, segment length, SOF dimensions và SOS.
- Policy: tối đa 2 MiB và 4096 × 4096 pixel.
- Tính SHA-256 và chỉ thay absolute span của `src`.
- Parse/hash lại sau edit; logo không đổi trả nguyên HTML.

## Phase 6 – Metadata scan

Đã triển khai:

- Fingerprint SHA-256, size và mtime của input.
- Safe ZIP inventory và artifact locator được tái sử dụng từ Phase 2–3.
- Đọc config và logo độc lập cho từng network.
- Một network lỗi trả `ERROR` nhưng không che kết quả network khác.
- Trạng thái `READY`, `WARNING`, `UNSUPPORTED`, `ERROR`.
- Common/mixed/unavailable aggregation cho game name, hai store link và logo hash.
- Re-aggregate theo tập network đang chọn.
- Deduplicate decoded logo payload theo SHA-256; không giữ HTML/base64 sau scan.
- Progress callback và cancellation trước/giữa các network.
- Unknown top-level entry trở thành bundle warning và vẫn nằm trong inventory để preserve.

## Production verification

Bundle:

`D:\unity\PlayableExports\SandyJam\PaidNetworks\T8_Shark_easy_yellowBrg_build_paid_20260824_101238\T8_Shark_easy_yellowBrg_build_paid_networks.zip`

Kết quả:

- 9/9 network ở trạng thái `READY`.
- Tất cả metadata aggregate ở trạng thái `COMMON`, available count 9.
- Logo 9 network giống nhau: PNG 360 × 360, 302.326 bytes.
- Chỉ giữ một decoded logo payload nhờ SHA-256 deduplication.
- Không có unknown-entry warning.
- Không ghi hoặc thay đổi bundle production.

## Automated quality gate

Kết quả cuối được lấy từ lần chạy quality gate gần nhất và ghi trong phần bàn giao của task.
