# ChangeLink Tool – Kết quả nghiên cứu đã hiệu chỉnh

## 1. Kết luận

Phương án phù hợp cho phiên bản đầu là **Python 3.12 + PySide6**, với core xử lý file tách khỏi UI. Công cụ nhận một bundle ZIP đầu ra của Luna paid-network exporter, đọc/chỉnh metadata và logo trong từng HTML, sau đó dựng lại bundle mà không đụng tới runtime ngoài các span mục tiêu.

Các kết luận dưới đây được tổng hợp từ `AboutProject.md`, build trong `D:\unity\PlayableExports` và mã nguồn exporter trong `D:\unity\Project\playablecar-SandyJam\Assets\Editor\PlayableExporter`.

## 2. Những điểm đã xác minh

### Metadata

Ba field nằm trong object đầu tiên của:

```js
packageConfig: Object.assign({
  "applicationName":"...",
  "iosLink":"...",
  "androidLink":"..."
}, window.LUNA_PLAYGROUND_PACKAGE_CONFIG || {})
```

Giá trị là JavaScript string theo dạng JSON string trong builder hiện tại. Parser cần hiểu escape và modifier chỉ thay nội dung chuỗi bằng encoding tương thích.

### Logo

Logo là icon của preloader, không phải một field `LogoIcon` trong package config:

```html
<img class="preloader__icon wrapper"
     id="asset/preloader/icon"
     src="data:image/png;base64,...">
```

Builder đọc file ảnh, suy ra MIME, encode base64 và thay toàn bộ thẻ preloader. Với ChangeLink Tool, thao tác an toàn hơn là tìm thẻ theo `id`, rồi chỉ thay giá trị `src`.

### Network và cấu trúc package

| Network | Kiểu artifact | Mức xác minh |
|---|---|---|
| GoogleAds | ZIP con, đúng một HTML | Builder + build mẫu |
| Mintegral | ZIP con, đúng một HTML | Builder + build mẫu |
| AppLovin | HTML trực tiếp | Builder + build mẫu |
| IronSource | HTML trực tiếp | Builder + build mẫu |
| Moloco | HTML trực tiếp | Builder + build mẫu |
| Unity | HTML trực tiếp | Builder + build mẫu |
| Vungle | ZIP con, `index.html` + media | Builder + build mẫu |
| Facebook | HTML trực tiếp | Builder + build mẫu 2026-08-24 |
| Tiktok | ZIP con, `index.html` + `config.json` | Builder + build mẫu 2026-08-24 |

Bundle mẫu ngày 2026-08-24 có đủ 9 network và xác nhận mọi HTML đều chứa đủ ba key cùng logo preloader. `Facebook/<build>.html` là artifact trực tiếp. `Tiktok/<build>.zip` chứa `index.html` và `config.json`; config mẫu là `{"playable_orientation":0,"playable_languages":["en","en"]}`. Danh sách network vẫn phải được coi là tập tùy chọn vì một bundle có thể chỉ export một phần network.

## 3. Những giả định cũ đã loại bỏ

- Không có bước người dùng chọn HTML sau khi chọn ZIP; tool tự nhận diện HTML trong từng artifact.
- Không quét ZIP đệ quy vô hạn. Chỉ đi theo adapter cấu trúc network, có giới hạn depth và kích thước.
- Không tìm logo bằng các pattern mơ hồ như mọi ảnh base64 hoặc key `logo`. Anchor chuẩn hiện tại là `id="asset/preloader/icon"`.
- Không dùng regex toàn cục dạng `"iosLink":".*?"` để replace. Phải scope vào `packageConfig`, đọc token chuỗi có escape và yêu cầu đúng một occurrence.
- Không coi tất cả network dùng cùng cách đóng gói. Vungle phải giữ media; TikTok phải giữ `config.json`; chỉ GoogleAds/Mintegral là ZIP một HTML.
- Không lấy giá trị của network đầu tiên làm giá trị chung nếu các network khác nhau. UI phải có trạng thái mixed và cho phép áp dụng có chủ đích.
- Không phụ thuộc production vào `D:\unity\...`; các đường dẫn này chỉ là nguồn nghiên cứu và nguồn tạo fixture ban đầu.

## 4. Kiến trúc đề xuất

```text
ChangeLinkTool/
├── pyproject.toml
├── src/change_link_tool/
│   ├── main.py
│   ├── domain/
│   │   ├── models.py
│   │   └── errors.py
│   ├── application/
│   │   ├── scan_bundle.py
│   │   └── export_bundle.py
│   ├── infrastructure/
│   │   ├── safe_zip.py
│   │   ├── network_adapters.py
│   │   ├── luna_config_editor.py
│   │   ├── preloader_logo_editor.py
│   │   └── output_verifier.py
│   └── ui/
│       ├── main_window.py
│       ├── workers.py
│       └── view_models.py
└── tests/
    ├── fixtures/
    ├── unit/
    └── integration/
```

### Ranh giới trách nhiệm

- `safe_zip`: đọc/extract/repack ZIP an toàn, giới hạn tài nguyên và chống path traversal.
- `network_adapters`: khai báo cách tìm HTML và các file bắt buộc của từng network.
- `luna_config_editor`: xác định đúng environment/packageConfig, trả về giá trị và span; encode rồi thay span từ phải sang trái.
- `preloader_logo_editor`: đọc data URI, validate MIME/base64, tính hash để so sánh và thay `src`.
- `scan_bundle`: lập inventory và kết quả parse theo network, không sửa dữ liệu.
- `export_bundle`: copy vào workspace, áp dụng thay đổi cho network được chọn, repack và commit output.
- `output_verifier`: mở lại artifact đầu ra, kiểm tra cấu trúc và parse lại giá trị mong đợi.
- `ui/workers`: chạy scan/export ngoài UI thread, gửi progress và hỗ trợ hủy trước giai đoạn commit.

## 5. Model dữ liệu cần thiết

```python
@dataclass(frozen=True)
class ArtifactLocation:
    network: str
    outer_entry: str
    inner_html_entry: str | None
    packaging_kind: str

@dataclass(frozen=True)
class ParsedMetadata:
    application_name: str
    ios_link: str
    android_link: str
    logo_mime: str | None
    logo_sha256: str | None

@dataclass
class NetworkScanResult:
    location: ArtifactLocation
    metadata: ParsedMetadata | None
    status: str
    warnings: list[str]
    errors: list[str]
```

Không lưu đường dẫn tạm làm định danh chính. `outer_entry` và `inner_html_entry` mới là chuỗi địa chỉ bền vững để ghi ngược đúng artifact.

## 6. Chiến lược parse và chỉnh sửa

### Package config

1. Tìm script gán `window.$environment`.
2. Dùng scanner cân bằng dấu ngoặc và nhận biết string/escape để xác định object đầu tiên của `Object.assign`.
3. Trong phạm vi này, tìm ba property bắt buộc.
4. Parse token string bằng JSON decoder; lưu span bắt đầu/kết thúc của value.
5. Nếu key thiếu, trùng hoặc value không phải string: trả lỗi rõ ràng, không sửa.
6. Khi ghi, encode bằng JSON string (`ensure_ascii=False`) và thay các span theo thứ tự offset giảm dần.
7. Parse lại nội dung vừa sửa trước khi đóng gói.

Không cần parse/serialize toàn bộ JavaScript AST ở MVP vì builder phát ra object literal ổn định; tuy nhiên scanner phải có test cho quote, backslash, Unicode, minified HTML và key giống nhau ngoài scope.

### Logo

1. Tìm opening tag `<img ...>` có attribute `id` đúng giá trị `asset/preloader/icon`, không phụ thuộc thứ tự attribute.
2. Yêu cầu đúng một thẻ.
3. Đọc `src`; nếu là data URI, validate MIME và base64 trước khi preview.
4. Ảnh thay thế chỉ chấp nhận định dạng đã cấu hình, có giới hạn dung lượng và kích thước pixel.
5. Encode thành data URI và chỉ thay value của `src`.
6. Không tự chuyển đổi ảnh trong MVP; nếu cần resize/compress, đưa thành chức năng có preview và xác nhận riêng.

## 7. Xử lý ZIP đúng và an toàn

- Kiểm tra magic/CRC và từ chối encrypted entry nếu chưa hỗ trợ.
- Chuẩn hóa entry bằng đường dẫn POSIX; từ chối path tuyệt đối, drive letter, `..`, NUL và entry trùng tên gây mơ hồ.
- Đặt giới hạn: số entry, dung lượng nén/giải nén, compression ratio, nesting depth và tổng dung lượng workspace.
- Không follow symlink khi extract.
- Mỗi network adapter kiểm tra file bắt buộc và phát hiện nhiều HTML ngoài dự kiến.
- Dựng output trong thư mục tạm cùng volume với đích; verify xong mới `os.replace` sang tên cuối.
- Nếu output đã tồn tại, UI phải yêu cầu tên khác hoặc xác nhận rõ; mặc định sinh `<input>_changed_<timestamp>.zip`.

## 8. UI và quy tắc mixed values

Sau scan, bảng network hiển thị status `Ready`, `Warning`, `Unsupported` hoặc `Error`. Panel editor tổng hợp như sau:

- Tất cả network Ready có cùng giá trị: hiển thị giá trị đó.
- Có nhiều giá trị: hiển thị trạng thái “Nhiều giá trị khác nhau”, không xem placeholder là dữ liệu mới.
- Field chỉ được áp dụng khi người dùng thực sự nhập/chọn giá trị mới hoặc bật “Apply”.
- Network lỗi mặc định không được chọn export.
- Preview logo chung chỉ hiện khi hash logo giống nhau; nếu khác, người dùng chọn từng dòng để xem.

## 9. Validation

- `applicationName`: bắt buộc sau trim, giới hạn độ dài hợp lý và cảnh báo ký tự điều khiển.
- `iosLink`: HTTPS, host `apps.apple.com`, không chứa credential.
- `androidLink`: HTTPS, host `play.google.com`, route/package hợp lệ ở mức cú pháp.
- Link rỗng chỉ được cho phép nếu nghiệp vụ xác nhận đây là trường hợp hợp lệ; mặc định MVP coi link rỗng là lỗi vì CTA sẽ hỏng.
- Logo: MIME cho phép, base64 hợp lệ, dung lượng dưới ngưỡng cấu hình; cảnh báo khi làm bundle vượt limit network.

Không thực hiện HTTP request để “kiểm tra link tồn tại” trong MVP vì gây chậm, phụ thuộc mạng và không đảm bảo store cho mọi vùng.

## 10. Kiểm thử và tiêu chí hoàn thành

### Unit test

- Parser đọc/ghi chuỗi thường, escape, Unicode và HTML minify.
- Key trùng ngoài packageConfig không bị sửa.
- Key thiếu/trùng trong scope bị từ chối.
- Logo theo các thứ tự attribute khác nhau; data URI hỏng bị từ chối.
- ZIP Slip, duplicate entry, oversized entry và nesting quá sâu bị chặn.

### Integration test

- Direct HTML artifact.
- Single-HTML nested ZIP.
- TikTok ZIP hai file.
- Vungle ZIP nhiều media, đảm bảo hash các file không sửa không đổi sau giải nén.
- Bundle có một network lỗi và nhiều network hợp lệ.
- Round-trip: scan → modify → export → scan lại và so expected metadata/logo.

### Smoke test desktop

- UI không treo khi scan/export bundle lớn.
- Cancel không để lại output hoàn chỉnh giả.
- Không ghi đè input.
- Chạy được trên máy Windows sạch sau khi đóng gói.

## 11. Công nghệ và đóng gói

- Python 3.12.
- PySide6 cho UI.
- Standard library cho core: `zipfile`, `tempfile`, `pathlib`, `hashlib`, `json`, `urllib.parse`.
- `pytest`, `pytest-qt` cho test.
- Ruff cho lint/format, mypy hoặc Pyright cho type checking.
- PyInstaller `--onedir` cho bản nội bộ đầu tiên; chỉ cân nhắc `--onefile` sau khi đo startup và false-positive antivirus.

Core không import PySide6 để test nhanh và có thể tái sử dụng bằng CLI trong tương lai.

## 12. Quyết định MVP đã chốt ở Phase 0

1. Không cho phép field đang Apply có giá trị rỗng.
2. Export là transaction toàn bundle; không partial commit.
3. Logo cho phép PNG/JPEG, tối đa 2 MiB và 4096 × 4096 pixel.
4. Facebook và TikTok đã xác nhận từ build 2026-08-24 và có fixture regression tối giản.
5. MVP chỉ hỗ trợ bundle tổng, chưa nhận artifact network đơn lẻ.

Chi tiết và hệ quả được ghi trong `docs/decisions/0001-mvp-policy.md`.
