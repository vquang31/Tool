# ADR 0001 – Chính sách MVP

Trạng thái: Được chọn làm mặc định an toàn ngày 2026-08-24. Owner có thể thay đổi trước khi khóa UX; mọi thay đổi phải cập nhật validation và test.

## Quyết định

1. `applicationName`, `iosLink` và `androidLink` không được rỗng khi người dùng bật Apply. Link phải dùng HTTPS và đúng host store dự kiến.
2. Export là transaction toàn bundle: bất kỳ network được chọn nào lỗi thì không commit output cuối.
3. Logo MVP chấp nhận PNG và JPEG theo file signature, tối đa 2 MiB và tối đa 4096 × 4096 pixel. Core Phase 0–2 chỉ ghi policy; validation pixel được triển khai ở Phase 5.
4. Facebook và Tiktok thuộc MVP. Contract đã được xác minh từ `T8_Shark_easy_yellowBrg_build_paid_20260824_101238`.
5. MVP chỉ nhận bundle ZIP tổng. Artifact network đơn lẻ được để ở backlog sau MVP.
6. Output mặc định dùng tên mới và không ghi đè input.

## Bằng chứng Facebook/Tiktok

- Outer bundle có `Facebook/T8_Shark_easy_yellowBrg_build.html`.
- Outer bundle có `Tiktok/T8_Shark_easy_yellowBrg_build.zip`.
- ZIP Tiktok chứa đúng `index.html` và `config.json`.
- `config.json` mẫu: `{"playable_orientation":0,"playable_languages":["en","en"]}`.
- Cả hai HTML có `applicationName`, `iosLink`, `androidLink` và `asset/preloader/icon`.

## Hệ quả

- UI phải phân biệt “không Apply” với value rỗng.
- Partial export không được bật trong MVP.
- Fixture/test không đọc trực tiếp đường dẫn `D:\unity`; dữ liệu test được dựng cục bộ từ HTML giả lập tối giản.
