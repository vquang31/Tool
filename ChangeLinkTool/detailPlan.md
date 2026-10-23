# ChangeLink Tool – Kế hoạch triển khai chi tiết

## Trạng thái triển khai

| Phase | Trạng thái ngày 2026-08-24 | Bằng chứng |
|---|---|---|
| Phase 0 | Hoàn thành | ADR policy, fixture tối giản, Facebook/Tiktok đã kiểm chứng bằng build thật |
| Phase 1 | Hoàn thành | Python project skeleton, dependency pins, Ruff, mypy strict, pytest, UI shell |
| Phase 2 | Hoàn thành | Safe ZIP/inventory, CRC/path/symlink/limit checks, safe extraction, network discovery và test |
| Phase 3 | Hoàn thành | Adapter/locator cho direct HTML, single-HTML ZIP, Tiktok ZIP và Vungle ZIP |
| Phase 4 | Hoàn thành | UTF-8 codec, scoped lexical parser, span editor và post-edit verification |
| Phase 5 | Hoàn thành | Exact preloader locator, PNG/JPEG validation, logo span editor và hash metadata |
| Phase 6 | Hoàn thành | Per-network metadata scan, fingerprint, progress/cancel, common/mixed aggregation và logo deduplication |
| Phase 7 | Hoàn thành | Transactional rebuild, logical preservation verifier, rollback và atomic no-overwrite commit |
| Phase 8 | Hoàn thành | PySide6 UI, mixed/apply workflow, preview, workers, progress/cancel và result dialog |
| Phase 9 | Hoàn thành kỹ thuật | Quality gate, PyInstaller `--onedir`, packaged smoke test và ZIP release; signing/EDR là external gate |
| Batch Folder 0.2 | Hoàn thành kỹ thuật | Recursive discovery, per-bundle transaction, failure isolation, batch UI, 102 tests và Windows release 0.2.0 |

## 1. Mục tiêu của kế hoạch

Xây dựng ứng dụng desktop Windows cho phép người dùng:

1. Chọn một bundle ZIP đã export từ Luna paid-network builder.
2. Xem các network và trạng thái artifact tương ứng.
3. Đọc `applicationName`, `iosLink`, `androidLink` và logo preloader trong từng HTML.
4. Nhận biết khi giá trị giữa các network không đồng nhất.
5. Chỉnh một hoặc nhiều field cho các network được chọn.
6. Xuất bundle ZIP mới đúng cấu trúc, không ghi đè input.
7. Tự kiểm tra lại output và báo kết quả theo từng network.

Kế hoạch ưu tiên tính toàn vẹn file và khả năng kiểm chứng. Tool không được “sửa đoán” khi cấu trúc HTML/ZIP không khớp contract.

## 2. Phạm vi

### 2.1. MVP bắt buộc

- Ứng dụng desktop Windows bằng Python 3.12 + PySide6.
- Input là bundle ZIP tổng.
- Scan và hiển thị các network có trong bundle.
- Hỗ trợ đã xác minh bằng mẫu:
  - GoogleAds.
  - Mintegral.
  - AppLovin.
  - IronSource.
  - Moloco.
  - Unity.
  - Vungle.
- Hỗ trợ Facebook và Tiktok; cấu trúc đã được xác minh bằng build ngày 2026-08-24 và phải có fixture regression trong repository.
- Đọc/chỉnh ba field trong `packageConfig`.
- Đọc, preview và thay logo preloader data URI.
- Cho phép chọn network được áp dụng.
- Preserve các entry/file không sửa.
- Repack đúng loại artifact của từng network.
- Verify output bằng cách mở và parse lại.
- Hiển thị progress, warning, lỗi và kết quả theo network.
- Đóng gói bản Windows `--onedir`.

### 2.2. Không thuộc MVP

- Batch nhiều bundle trong một lần chạy.
- Tải link store để kiểm tra tồn tại.
- Upload artifact lên ad network.
- Chỉnh orientation, languages hoặc runtime config khác.
- Tự resize/compress/chuyển định dạng logo.
- Hỗ trợ HTML/build không xuất từ builder đã mô tả.
- CLI public; core vẫn được thiết kế tách UI để có thể thêm CLI sau.

## 3. Quyết định kỹ thuật đã chốt

| Chủ đề | Quyết định |
|---|---|
| Runtime | Python 3.12 |
| Desktop UI | PySide6 |
| Kiến trúc | Domain/application/infrastructure/UI tách biệt |
| ZIP | `zipfile` + lớp kiểm tra an toàn riêng |
| Parse config | Scanner theo scope và span, không regex replace toàn file |
| Parse logo | Tìm opening tag theo `id`, chỉ thay span của `src` |
| Ghi HTML | UTF-8; phát hiện BOM/encoding và bảo toàn khi có thể |
| Export | Workspace tạm → repack → verify → atomic commit |
| Input protection | Không bao giờ ghi vào input |
| Test | pytest + pytest-qt + fixtures nhỏ |
| Packaging | PyInstaller `--onedir` ở bản đầu |

## 4. Các contract phải giữ

### 4.1. Contract metadata

Ba property bắt buộc nằm trong object đầu tiên của `packageConfig: Object.assign({...}, ...)`:

```text
applicationName
iosLink
androidLink
```

Mỗi property phải xuất hiện đúng một lần trong scope. Value phải là string literal hợp lệ. Key giống nhau ngoài scope không được tác động.

### 4.2. Contract logo

Logo là `src` của thẻ có:

```text
id="asset/preloader/icon"
```

MVP yêu cầu đúng một thẻ. Logo hiện tại có thể được đọc nếu là data URI hợp lệ. Khi thay, tool tạo data URI từ file ảnh đã validate.

### 4.3. Contract package theo network

| Adapter | Đầu vào trong outer ZIP | HTML mục tiêu | File phải giữ |
|---|---|---|---|
| GoogleAds | `<network>/*.zip` | HTML duy nhất trong ZIP con | Toàn bộ entry khác; theo contract hiện tại không có |
| Mintegral | `<network>/*.zip` | HTML duy nhất trong ZIP con | Toàn bộ entry khác; theo contract hiện tại không có |
| AppLovin | `<network>/*.html` | File HTML đó | Mọi sibling entry |
| Facebook | `<network>/*.html` | File HTML đó | Mọi sibling entry |
| IronSource | `<network>/*.html` | File HTML đó | Mọi sibling entry |
| Moloco | `<network>/*.html` | File HTML đó | Mọi sibling entry |
| Unity | `<network>/*.html` | File HTML đó | Mọi sibling entry |
| Tiktok | `<network>/*.zip` | `index.html` | `config.json` và mọi entry khác |
| Vungle | `<network>/*.zip` | `index.html` | Toàn bộ media/path bên trong |

Nếu artifact có nhiều candidate trái contract, adapter trả `Error/Ambiguous`; không tự chọn file đầu tiên.

## 5. Cấu trúc repository dự kiến

```text
ChangeLinkTool/
├── AboutProject.md
├── ChangeLinkTool_Research.md
├── detailPlan.md
├── README.md
├── pyproject.toml
├── requirements-lock.txt
├── src/
│   └── change_link_tool/
│       ├── __init__.py
│       ├── main.py
│       ├── settings.py
│       ├── domain/
│       │   ├── models.py
│       │   ├── enums.py
│       │   └── errors.py
│       ├── application/
│       │   ├── scan_bundle.py
│       │   ├── build_edit_request.py
│       │   └── export_bundle.py
│       ├── infrastructure/
│       │   ├── safe_zip.py
│       │   ├── html_codec.py
│       │   ├── luna_config_editor.py
│       │   ├── preloader_logo_editor.py
│       │   ├── network_adapters.py
│       │   └── output_verifier.py
│       └── ui/
│           ├── main_window.py
│           ├── network_table_model.py
│           ├── edit_panel.py
│           ├── result_dialog.py
│           ├── view_models.py
│           └── workers.py
├── tests/
│   ├── fixtures/
│   ├── unit/
│   ├── integration/
│   └── ui/
├── scripts/
│   ├── build_windows.ps1
│   └── smoke_test.ps1
└── packaging/
    └── ChangeLinkTool.spec
```

## 6. Domain model

### 6.1. Các model chính

- `NetworkId`: enum chuẩn hóa tên network và alias casing.
- `PackagingKind`: `DIRECT_HTML`, `SINGLE_HTML_ZIP`, `TIKTOK_ZIP`, `VUNGLE_ZIP`.
- `ArchiveAddress`: outer entry, optional inner entry, network và packaging kind.
- `ParsedMetadata`: ba field, MIME/hash/logo bytes hoặc reference preview có giới hạn.
- `NetworkScanResult`: address, metadata, status, warnings, errors.
- `BundleScanResult`: input path, fingerprint, danh sách network, lỗi cấp bundle.
- `FieldEdit[T]`: `apply: bool` và `value`; tách “không sửa” khỏi “sửa thành rỗng”.
- `EditRequest`: network được chọn và các `FieldEdit`.
- `NetworkExportResult`: success, warning/error, output address, verification result.
- `BundleExportResult`: output path, tổng hợp kết quả và trạng thái complete/partial/failed.

### 6.2. Invariant

- Domain model không giữ object `ZipFile` hoặc file handle lâu dài.
- Không dùng path giải nén tạm làm identity.
- Kết quả scan gắn SHA-256 hoặc size + modified time của input; trước export phải phát hiện input đã thay đổi.
- `FieldEdit.apply=False` tuyệt đối không thay field, kể cả UI đang hiển thị placeholder mixed.

## 7. Kế hoạch theo giai đoạn

## Phase 0 – Chốt yêu cầu và tạo fixture

### Công việc

1. Chốt 5 câu hỏi sản phẩm:
   - Có cho link rỗng không?
   - Partial success có được xuất bundle hay không?
   - Logo cho phép MIME nào, byte/pixel tối đa bao nhiêu?
   - Facebook/Tiktok đã có build thật để xác minh; tạo fixture tối giản từ contract đã kiểm chứng.
   - Có cần input artifact đơn lẻ không?
2. Chọn một bundle mẫu đã được phép dùng cho nghiên cứu.
3. Tạo fixture tối giản, loại bỏ runtime/assets không cần thiết nhưng giữ đúng cấu trúc ZIP/HTML.
4. Tạo fixture cho từng trường hợp lỗi: thiếu key, key trùng, logo hỏng, ZIP ambiguous, Zip Slip.
5. Ghi nguồn gốc và quyền sử dụng fixture trong `tests/fixtures/README.md`.

### Đầu ra

- Decision log trong README hoặc ADR.
- Bộ fixture không chứa dữ liệu nhạy cảm và đủ cho test offline.
- Ma trận network chuyển từ `verified by builder` sang `verified by fixture` khi có bằng chứng.

### Tiêu chí hoàn thành

- Mọi quyết định ảnh hưởng validation/UX có owner và trạng thái.
- Test không phụ thuộc `D:\unity\...`.

## Phase 1 – Khởi tạo dự án và quality gate

### Công việc

1. Tạo `pyproject.toml`, src layout và entry point.
2. Khóa version Python/PySide6/test tools.
3. Cấu hình Ruff, type checker và pytest.
4. Thêm logging chuẩn, không log toàn bộ HTML/base64.
5. Thêm CI/local script chạy lint → type check → test.
6. Tạo exception hierarchy: input, archive, parse, validation, export, verification.

### Đầu ra

- App skeleton mở được window trống.
- `pytest` và quality gate chạy bằng một lệnh.

### Tiêu chí hoàn thành

- Import core không cần khởi tạo Qt.
- Test mẫu pass; lint và type check không có lỗi baseline.

## Phase 2 – Safe ZIP và inventory

### Công việc

1. Đọc central directory mà chưa extract.
2. Chuẩn hóa path POSIX và kiểm tra:
   - Absolute path/drive/UNC.
   - `..`, NUL, empty/duplicate normalized path.
   - Symlink qua external attributes.
   - Encrypted entry.
3. Định nghĩa limit cấu hình:
   - Số entry outer/inner.
   - Tổng uncompressed bytes.
   - Max single entry.
   - Compression ratio.
   - Depth tối đa (MVP: outer + một ZIP con).
4. Chạy `testzip()`/CRC trong bước validate sâu.
5. Nhận diện top-level network case-insensitive nhưng map về tên chuẩn.
6. Báo unknown folders dưới dạng warning; vẫn preserve khi export.

### Test bắt buộc

- ZIP bình thường, ZIP rỗng, ZIP hỏng.
- Zip Slip bằng `/`, drive, `../` và mixed separator.
- Hai entry normalize về cùng path.
- ZIP bomb giả lập bằng metadata/limit thấp.
- Unknown network và network trùng do khác casing.

### Tiêu chí hoàn thành

- Không extract artifact không an toàn.
- Inventory deterministic: cùng input luôn cho cùng thứ tự/kết quả.

## Phase 3 – Network adapter và locator

### Công việc

1. Xây `NetworkAdapter` interface:
   - `match_outer_entries`.
   - `locate_html`.
   - `validate_required_entries`.
   - `rebuild_artifact`.
2. Implement nhóm direct HTML.
3. Implement GoogleAds/Mintegral single-HTML ZIP.
4. Implement Vungle ZIP có `index.html` và media.
5. Implement Tiktok ZIP có `index.html` + `config.json` theo build đã xác minh.
6. Facebook dùng direct adapter và fixture regression riêng.
7. Phát hiện 0/nhiều candidate và tạo lỗi có context.

### Test bắt buộc

- Mỗi packaging kind có happy path.
- Thiếu/multiple HTML.
- Tiktok thiếu `config.json`.
- Vungle giữ path lồng sâu và binary media.
- Sibling/unknown entry không bị bỏ.

### Tiêu chí hoàn thành

- Mỗi artifact có `ArchiveAddress` chính xác.
- Không cần extract toàn bộ bundle chỉ để locate HTML.

## Phase 4 – HTML codec và Luna config editor

### Công việc

1. Phát hiện UTF-8 BOM, UTF-8 và lỗi decode; không silently replace byte lỗi.
2. Tìm script `window.$environment` có kiểm soát scope.
3. Viết lexical scanner nhận biết:
   - Single/double quoted string.
   - Escape sequence.
   - Line/block comment nếu xuất hiện.
   - Balanced `{}`, `()`, `[]`.
4. Xác định object đầu tiên của `packageConfig: Object.assign`.
5. Tìm property và span value cho ba key.
6. Decode/encode string bằng quy tắc JSON-compatible của builder.
7. Thay span theo offset giảm dần.
8. Parse lại và so giá trị sau sửa.

### Test bắt buộc

- HTML formatted/minified.
- Dấu quote, backslash, newline escape và Unicode trong game name/link.
- Key trùng ngoài package config.
- Thiếu/trùng key trong scope.
- Object hoặc script chưa đóng.
- BOM và decode error.
- Chỉ các byte/span mục tiêu thay đổi.

### Tiêu chí hoàn thành

- Round-trip không edit trả nguyên byte HTML.
- Edit làm thay đổi đúng ba span được yêu cầu, không serialize lại toàn document.

## Phase 5 – Logo reader/editor

### Công việc

1. Tách opening tag HTML đủ để đọc attribute và span, không serialize DOM.
2. Tìm tag theo exact `id` không phụ thuộc attribute order/casing phù hợp HTML.
3. Đọc `src`, parse `data:<mime>;base64,<payload>` và validate strict base64.
4. Tính SHA-256, kích thước byte và metadata preview.
5. Validate file logo mới theo signature thực, không chỉ extension.
6. Giới hạn bytes/pixels; decode preview bằng Qt ở UI layer với guard.
7. Thay riêng span `src`; parse lại và so hash.

### Test bắt buộc

- PNG/JPEG hợp lệ theo policy.
- Attribute đổi thứ tự, quote đơn/kép và whitespace.
- Nhiều tag/thiếu tag.
- MIME-extension mismatch, base64 hỏng, payload quá lớn.
- Ảnh base64 khác không bị chạm.

### Tiêu chí hoàn thành

- Preview không cần ghi logo ra thư mục cố định.
- Chỉ `src` của đúng preloader icon thay đổi.

## Phase 6 – Scan use case và mixed-value aggregation

### Công việc

1. Orchestrate: validate bundle → inventory → adapter locate → parse HTML/logo.
2. Xử lý từng network độc lập và thu warning/error.
3. Tính trạng thái `Ready`, `Warning`, `Unsupported`, `Error`.
4. Aggregate ba field theo selected/ready networks.
5. Aggregate logo bằng SHA-256.
6. Không giữ toàn bộ HTML/base64 trong view model sau khi scan nếu không cần.
7. Có callback progress và cancellation token.

### Tiêu chí hoàn thành

- Một network lỗi không làm mất kết quả scan của network khác.
- Mixed value được biểu diễn bằng state riêng, không bằng chuỗi rỗng.
- Cancel giải phóng file handles và workspace.

## Phase 7 – Export transaction và verifier

### Công việc

1. Validate `EditRequest` và network selection.
2. Kiểm tra input fingerprint chưa đổi từ lúc scan.
3. Tạo workspace tạm trên cùng volume với output.
4. Copy/rebuild outer ZIP, sửa đúng artifact được chọn:
   - Direct HTML: thay entry HTML.
   - Nested ZIP: rebuild ZIP con và giữ mọi entry khác.
   - Network không chọn/unknown entry: copy nguyên nội dung logic.
5. Không làm mất empty directories nếu contract cần; thống nhất compression policy.
6. Verify file tạm:
   - Mở outer/inner ZIP.
   - Kiểm tra structure contract.
   - Parse lại metadata/logo.
   - So expected cho network được sửa.
   - So không đổi cho network không chọn.
   - So hash nội dung entry không chỉnh ở mức uncompressed bytes.
7. Commit bằng `os.replace` khi pass.
8. Dọn workspace trong `finally`; giữ report lỗi, không giữ HTML/base64 nhạy cảm.

### Chính sách lỗi đề xuất

- Mặc định transaction toàn bundle: network được chọn nào fail thì không commit output.
- Có thể thêm “Export các network hợp lệ” sau khi product xác nhận partial success; nếu bật phải báo rõ bundle partial.

### Test bắt buộc

- Full success, validation fail, repack fail, verify fail.
- Output tồn tại và naming collision.
- Disk-full/permission error mô phỏng.
- Input đổi sau scan.
- Network không chọn giữ metadata/hash logic.
- Vungle giữ nguyên media bytes.

### Tiêu chí hoàn thành

- Không có file output cuối nếu verify fail.
- Input hash không đổi sau mọi test.
- Output scan lại cho đúng expected data.

## Phase 8 – UI desktop

### Bố cục

```text
Input ZIP [path........................] [Chọn file]

Network table
[x] Network | Artifact | Parse status | Current values | Message

Edit panel
[Apply] Game name    [.............................]
[Apply] iOS link     [.............................]
[Apply] Android link [.............................]
[Apply] Logo         [preview] [Chọn ảnh] [Bỏ thay đổi]

[progress/status...................................]
[Save & Export]
```

### Công việc

1. File dialog chỉ chọn `.zip`, vẫn kiểm tra content thay vì tin extension.
2. Table model có checkbox chỉ bật cho network edit được.
3. Selection thay đổi cập nhật mixed state và preview.
4. Mỗi field có trạng thái Apply rõ ràng.
5. Validation inline và summary trước export.
6. Scan/export chạy trên worker thread; signal chỉ truyền DTO nhỏ.
7. Disable action xung đột khi job chạy.
8. Cancel an toàn trước commit; không cancel giữa atomic replace.
9. Result dialog hiển thị đường dẫn output, per-network result và nút mở folder.
10. Lưu setting không nhạy cảm: thư mục gần nhất, kích thước window; không lưu HTML/logo base64.

### Test UI

- Same values, mixed values, missing values.
- Chọn/bỏ network cập nhật aggregate đúng.
- Placeholder mixed không vô tình được lưu.
- Worker error hiện thông báo có thể hành động.
- Window vẫn responsive với fixture lớn.

### Tiêu chí hoàn thành

- Người dùng hoàn thành happy path không cần xem log kỹ thuật.
- Không có thao tác nào ghi đè input.

## Phase 9 – Hardening, packaging và phát hành nội bộ

### Công việc

1. Chạy toàn bộ quality gate.
2. Profiling scan/export trên bundle thực tế nhỏ/lớn.
3. Kiểm tra memory khi logo/HTML lớn; bảo đảm giải phóng bytes sau task.
4. Sanitize log và exception UI.
5. Tạo icon/version metadata cho EXE.
6. Build PyInstaller `--onedir` bằng script reproducible.
7. Smoke test trên máy Windows không có Python.
8. Kiểm tra antivirus/signing theo quy trình công ty.
9. Viết README người dùng và troubleshooting.
10. Tạo release checklist và checksum artifact.

### Tiêu chí phát hành MVP

- Tất cả test bắt buộc pass.
- Không có lỗi severity cao về path traversal, overwrite hoặc data loss.
- 7 network đã xác minh chạy round-trip với fixture/build mẫu được phép.
- Facebook/Tiktok được bật khi fixture regression và round-trip pass trong quality gate.
- EXE chạy trên máy sạch, scan/export thành công và input không đổi.
- README mô tả giới hạn và cách lấy log hỗ trợ.

## 8. Thứ tự phụ thuộc

```text
Requirement decisions + fixtures
            ↓
Project skeleton + quality gate
            ↓
Safe ZIP → Network adapters
            ↓
Config editor + Logo editor
            ↓
Scan use case + mixed aggregation
            ↓
Export transaction + verifier
            ↓
Desktop UI
            ↓
Hardening + packaging + release
```

UI skeleton có thể làm sớm, nhưng kết nối Save chỉ thực hiện sau khi transaction/verifier ổn định.

## 9. Backlog ưu tiên

### P0 – Chặn phát hành nếu thiếu

- ZIP safety và resource limits.
- Locator đúng cho từng packaging kind.
- Scoped config parser/editor.
- Exact preloader logo editor.
- Transactional export và output verification.
- Mixed-value UX.
- Input never overwritten.
- Round-trip integration tests cho network được bật.

### P1 – Cần có cho trải nghiệm nội bộ tốt

- Progress/cancel.
- Detailed per-network result.
- Open output folder.
- Logging quay vòng và sanitized.
- Windows packaging script và clean-machine smoke test.

### P2 – Sau MVP

- Batch bundle.
- CLI.
- Drag & drop.
- Auto resize/compress logo với preview.
- Preset link theo game.
- Artifact đơn lẻ.
- Export partial có lựa chọn.
- Update mechanism/signing automation.

## 10. Rủi ro và phương án giảm thiểu

| Rủi ro | Tác động | Giảm thiểu |
|---|---|---|
| HTML builder đổi format | Parser không tìm được field | Scope scanner, contract version, fixture từ nhiều build, fail closed |
| Regex sửa nhầm runtime | Playable hỏng | Span-based editor + parse lại + byte-diff test |
| ZIP độc hại/bomb | Ghi file ngoài workspace, hết disk/RAM | Path normalization, limits, no symlink, bounded depth |
| Vungle mất media | Artifact không chạy | Adapter riêng, preserve/hash mọi entry không sửa |
| Giá trị giữa network khác nhau | Tool ghi đè ngoài ý muốn | Mixed state + explicit Apply + selected networks |
| Facebook/Tiktok có ít mẫu lịch sử | Builder thay đổi mà không phát hiện | Duy trì fixture 2026-08-24 tối giản và round-trip test |
| Logo quá lớn | Vượt limit network | Byte/pixel validation và cảnh báo size delta |
| UI freeze | Trải nghiệm kém | Worker thread, progress, cancellation |
| Output lỗi nhưng trông hoàn chỉnh | Người dùng upload nhầm | Temp output, verify trước atomic commit |
| Input thay đổi sau scan | Ghi dựa trên dữ liệu cũ | Fingerprint check ngay trước export |
| Antivirus false-positive | Không triển khai được | `--onedir`, ký số nếu có, smoke test sớm |

## 11. Ma trận kiểm thử nghiệm thu

| Case | Kỳ vọng |
|---|---|
| Bundle đủ 7 network đã xác minh | Tất cả Ready, đọc đúng metadata/logo |
| Bundle thiếu vài network | Không lỗi cấp bundle; chỉ hiển thị network có mặt |
| Một network HTML lỗi | Network đó Error; network khác vẫn đọc được |
| Giá trị giống nhau | Panel hiển thị common value |
| Giá trị khác nhau | Panel hiển thị mixed; không auto-apply |
| Chỉ sửa iOS link cho 2 network | Chỉ 2 HTML và đúng field đổi |
| Thay logo | Preview/hash mới đúng, các ảnh khác giữ nguyên |
| Không chọn Apply | Field giữ nguyên hoàn toàn |
| ZIP con Vungle | `index.html` đổi, media bytes giữ nguyên |
| Unknown folder/entry | Được preserve và có warning nếu cần |
| ZIP Slip/bomb/encrypted | Bị từ chối trước extract/export |
| Output verify fail | Không tạo output cuối |
| Input file | Hash trước/sau giống nhau |
| Output scan lại | Giá trị khớp edit request và structure hợp lệ |

## 12. Definition of Done

Một hạng mục chỉ được coi là hoàn thành khi:

- Code có type hints và không vi phạm ranh giới layer.
- Có unit/integration test cho happy path và lỗi quan trọng.
- Error message có network/archive context nhưng không lộ base64/HTML lớn.
- Không mở file handle/workspace sau khi kết thúc hoặc cancel.
- Tài liệu contract liên quan đã cập nhật.
- Quality gate pass.

MVP chỉ hoàn thành khi toàn bộ tiêu chí phát hành ở Phase 9 được đáp ứng, không chỉ khi UI đã có thể tạo ZIP.

## 13. Ước lượng tương đối

Ước lượng dùng “ngày công kỹ thuật” và cần hiệu chỉnh sau Phase 0:

| Giai đoạn | Ước lượng |
|---|---:|
| Phase 0 – Requirement/fixture | 1–2 |
| Phase 1 – Skeleton/quality | 1 |
| Phase 2 – Safe ZIP | 2–3 |
| Phase 3 – Network adapters | 2–3 |
| Phase 4 – Config editor | 2–4 |
| Phase 5 – Logo editor | 1–2 |
| Phase 6 – Scan/aggregation | 1–2 |
| Phase 7 – Export/verifier | 3–4 |
| Phase 8 – UI | 3–5 |
| Phase 9 – Hardening/release | 2–3 |
| **Tổng MVP dự kiến** | **18–29 ngày công** |

Ước lượng trên dành cho một kỹ sư, đã gồm test kỹ thuật nhưng chưa gồm thời gian chờ quyết định nghiệp vụ, signing certificate hoặc sửa lỗi phát hiện từ UAT.

## 14. Bước bắt đầu đề xuất

Phase 0–9 đã hoàn thành về mặt kỹ thuật. Trước khi phân phối rộng:

1. Chạy UAT tương tác trên một máy Windows sạch.
2. Gửi ZIP/EXE qua kiểm tra antivirus/EDR nội bộ.
3. Ký số EXE nếu công ty cung cấp certificate.
4. Sau UAT, đóng băng version và ghi release notes chính thức.
