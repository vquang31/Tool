# Mô tả dự án ChangeLink Tool

## 1. Mục tiêu

ChangeLink Tool là ứng dụng desktop dùng để đọc và chỉnh sửa metadata trong **bundle ZIP đã export cho các ad network từ Luna**, gồm:

- Tên game: `applicationName`.
- Link App Store: `iosLink`.
- Link Google Play: `androidLink`.
- Logo preloader: ảnh trong thẻ có `id="asset/preloader/icon"`.

Tool chỉ chỉnh các dữ liệu trên và phải giữ nguyên runtime, script, tài nguyên, cấu trúc đóng gói và hành vi của playable.

## 2. Đầu vào

Người dùng chọn **một file `.zip` bundle tổng**. Bên trong bundle có các thư mục theo network. Danh sách network do builder hiện tại hỗ trợ:

- GoogleAds
- Facebook
- Tiktok
- Mintegral
- IronSource
- Unity
- AppLovin
- Vungle
- Moloco

Không được giả định mọi network đều xuất hiện trong một bundle.

### Cấu trúc artifact theo network

| Network | Cấu trúc dự kiến |
|---|---|
| GoogleAds | `<network>/<build>.zip`, ZIP con chứa đúng một HTML |
| Mintegral | `<network>/<build>.zip`, ZIP con chứa đúng một HTML |
| AppLovin | `<network>/<build>.html` |
| Facebook | `<network>/<build>.html` |
| IronSource | `<network>/<build>.html` |
| Moloco | `<network>/<build>.html` |
| Unity | `<network>/<build>.html` |
| Tiktok | `<network>/<build>.zip`, thường chứa `index.html` và `config.json` |
| Vungle | `<network>/<build>.zip`, chứa `index.html` và các media ngoài HTML |

Cả 9 network đã được đối chiếu với mã nguồn builder và build mẫu trong `D:\unity\PlayableExports`. Riêng Facebook và Tiktok được xác minh bổ sung từ bundle `T8_Shark_easy_yellowBrg_build_paid_20260824_101238`: Facebook là HTML trực tiếp; Tiktok là ZIP con chứa `index.html` và `config.json`.

Tool phải tìm HTML theo cấu trúc artifact của từng network, không quét ZIP đệ quy không giới hạn và không mặc định rằng ZIP con chỉ chứa HTML.

## 3. Dữ liệu cần đọc và chỉnh sửa

### 3.1. Package config

Trong HTML có script tương tự:

```js
window.$environment = {
  packageConfig: Object.assign({
    "applicationName":"Jelly Cat Sort: Loop Puzzle",
    "iosLink":"https://apps.apple.com/us/app/jelly-cat-sort-loop-puzzle/id6781915877",
    "androidLink":"https://play.google.com/store/apps/details?id=com.horus.jelly.cat.sort"
  }, window.LUNA_PLAYGROUND_PACKAGE_CONFIG || {})
}
```

Tool phải giới hạn tìm kiếm trong object đầu tiên của `packageConfig: Object.assign(...)`, đọc đúng chuỗi JavaScript/JSON có escape và chỉ thay span giá trị. Không được replace toàn file theo tên key vì cùng key có thể xuất hiện trong network bridge hoặc runtime.

### 3.2. Logo preloader

Logo không phải `LogoIcon` trong `packageConfig`. Build thực tế sử dụng:

```html
<img class="preloader__icon wrapper"
     id="asset/preloader/icon"
     src="data:image/png;base64,...">
```

Tool xác định thẻ bằng `id="asset/preloader/icon"`, đọc/thay riêng giá trị `src`, và hỗ trợ data URI ảnh hợp lệ. Không được thay các ảnh base64 khác trong HTML.

## 4. Luồng sử dụng

1. Người dùng mở ứng dụng.
2. Chọn bundle ZIP đầu vào.
3. Tool kiểm tra ZIP an toàn, nhận diện network và artifact của từng network.
4. Tool tìm HTML đúng theo từng loại artifact, đọc metadata và logo.
5. UI hiển thị danh sách network, trạng thái, giá trị hiện có và cảnh báo nếu các network không đồng nhất.
6. Người dùng chọn các network cần áp dụng và chỉnh tên game, iOS link, Android link hoặc logo.
7. Tool validate dữ liệu trước khi lưu.
8. Người dùng bấm **Save & Export** và chọn thư mục đích.
9. Tool chỉnh HTML, đóng gói lại đúng cấu trúc, kiểm tra lại output và ghi bundle mới. Không ghi đè file gốc.
10. UI hiển thị kết quả riêng cho từng network và đường dẫn file đầu ra.

## 5. Yêu cầu UI tối thiểu

- Ô chọn ZIP và hiển thị đường dẫn.
- Bảng network gồm: chọn/bỏ chọn, network, artifact/HTML tìm được, trạng thái parse, cảnh báo.
- Các field: Game Name, iOS Link, Android Link.
- Preview logo, nút chọn logo mới và nút giữ nguyên/xóa thay đổi đang chọn.
- Trạng thái “mixed values” nếu các network có dữ liệu khác nhau; không tự lấy network đầu tiên rồi che giấu sai khác.
- Nút Save & Export chỉ bật khi input hợp lệ và có ít nhất một network được chọn.
- Progress, log ngắn gọn và bảng kết quả thành công/thất bại.

## 6. Nguyên tắc an toàn và toàn vẹn

- Không sửa file ZIP gốc.
- Chặn Zip Slip (`../`, path tuyệt đối), symlink/reparse bất thường, ZIP hỏng, nesting quá sâu và kích thước giải nén vượt giới hạn.
- Mỗi field phải tìm thấy đúng một lần trong phạm vi config; trường hợp thiếu hoặc trùng phải báo lỗi thay vì sửa đoán.
- Chỉ thay những span cần thiết, giữ nguyên phần còn lại của HTML.
- Export qua file tạm rồi đổi tên nguyên tử khi toàn bộ bước bắt buộc đã hoàn tất.
- Sau export phải mở lại bundle, parse lại các giá trị, kiểm tra logo và cấu trúc artifact.
- Khi scan, một network lỗi không làm mất kết quả đọc của các network khác. Khi export, mặc định không commit bundle nếu bất kỳ network được chọn nào thất bại; chỉ cho phép partial success nếu owner xác nhận chính sách này và UI cảnh báo rõ.

## 7. Nguồn tham chiếu đã kiểm tra

- Build mẫu: `D:\unity\PlayableExports`.
- Builder: `D:\unity\Project\playablecar-SandyJam\Assets\Editor\PlayableExporter`.
- Pattern logo: `Contracts\LunaSourceContract.cs` và `LunaXSharedCoreBuilder.cs`.
- Quy tắc đóng gói: `PlayableAdsExporter.cs` và `Verification\PlayableExportVerifier.cs`.

Các nguồn ngoài repository chỉ dùng để xác minh yêu cầu. Test của ChangeLink Tool cần có fixture nhỏ, hợp pháp và ổn định trong chính dự án, không phụ thuộc tuyệt đối vào các đường dẫn máy cục bộ trên.
