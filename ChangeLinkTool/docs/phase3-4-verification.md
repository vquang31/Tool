# Phase 3–4 verification

Ngày kiểm chứng: 2026-08-24.

## Phase 3

Đã triển khai bốn packaging kind:

- `DIRECT_HTML`: AppLovin, Facebook, IronSource, Moloco, Unity.
- `SINGLE_HTML_ZIP`: GoogleAds, Mintegral.
- `TIKTOK_ZIP`: ZIP con bắt buộc có `index.html` và `config.json`.
- `VUNGLE_ZIP`: ZIP con bắt buộc có root `index.html`, cho phép media/entry bổ sung.

Locator yêu cầu đúng một artifact trực tiếp dưới thư mục network và trả `ArtifactLocation` gồm network, packaging kind, outer entry và optional inner HTML entry. Trường hợp thiếu hoặc ambiguous sẽ fail-closed.

## Phase 4

Đã triển khai:

- UTF-8 strict decoder/encoder, giữ nguyên chính sách BOM.
- Tìm đúng script gán `window.$environment`.
- Lexical masking cho string và comment.
- Xác định object environment, direct `packageConfig: Object.assign(...)` và object argument đầu tiên bằng balanced delimiters.
- Đọc đúng một `applicationName`, `iosLink`, `androidLink` ở top level.
- Lưu absolute value spans và thay từ offset giảm dần.
- Encode an toàn `<`, `>`, `&`, U+2028 và U+2029 cho embedded script.
- Parse lại và so expected value sau mỗi edit.

## Production verification

Bundle dùng để kiểm chứng:

`D:\unity\PlayableExports\SandyJam\PaidNetworks\T8_Shark_easy_yellowBrg_build_paid_20260824_101238\T8_Shark_easy_yellowBrg_build_paid_networks.zip`

Kết quả:

- Locator xác định đúng 9/9 artifact.
- Parser đọc đúng 9/9 HTML; tất cả có application name `Sandy Jam: Sand Puzzle`.
- In-memory edit và post-edit parse pass 9/9 HTML với Unicode cùng chuỗi chứa `</script>` và `&`.
- Không ghi hoặc thay đổi bundle production.

## Automated quality gate

- 57 test pass tại thời điểm hoàn thành implementation ban đầu; tổng cuối được lấy từ lần chạy quality gate gần nhất.
- Ruff pass.
- mypy strict pass.
