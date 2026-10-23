# Test fixtures

Fixtures được tạo từ contract đã kiểm chứng, không sao chép runtime, game asset hoặc logo production.

- `minimal_luna.html`: HTML giả lập tối giản chứa package config và preloader icon.
- Các ZIP được dựng trong test bằng helper để dễ kiểm tra happy path và các trường hợp độc hại.
- Facebook dùng HTML trực tiếp.
- Tiktok dùng ZIP chứa `index.html` và `config.json`.

Nguồn contract: builder nội bộ và build mẫu `T8_Shark_easy_yellowBrg_build_paid_20260824_101238`, kiểm chứng ngày 2026-08-24.
