# Đặc tả hệ thống thiết kế — `workspace`

Hệ thống thiết kế dành cho các sản phẩm làm việc giàu dữ liệu, tối ưu tốc độ quét thông tin và thao tác bàn phím. Thẩm mỹ đến từ nhịp chữ, căn chỉnh, mật độ và phân cấp bề mặt — tái tạo hoàn toàn bằng code, không phụ thuộc ảnh hay minh họa.

## Khi nào dùng

- Ứng dụng quản trị (admin), CRM, vận hành nội bộ, tài chính doanh nghiệp, công cụ cho lập trình viên.
- Màn hình có bảng dữ liệu nhiều cột, bộ lọc, biểu mẫu chỉnh sửa và thao tác lặp lại hằng ngày.
- Sản phẩm cần hỗ trợ cả chế độ sáng/tối và hai mức mật độ hiển thị (`compact` mặc định, `comfortable` tùy chọn).

## Khi không dùng

- Trang đích tiếp thị (landing page), báo chí, thương mại điện tử lấy ảnh lớn hoặc cảm xúc thương hiệu làm trung tâm.
- Ứng dụng học tập vui nhộn, giải trí hoặc sản phẩm tiêu dùng cần nhiều minh họa và khoảng trắng rộng.

## Nguyên tắc thị giác

- **Màu và bề mặt:** Thang trung tính mát có độ bão hòa rất thấp, kết hợp một màu nhấn duy nhất (xanh mòng két trầm) cho hành động chính, trạng thái chọn và vòng focus.
- **Typography:** Font Inter Variable (hỗ trợ đầy đủ dấu tiếng Việt), thang chữ gọn (`sm` 13px, `base` 14px, `xl` 18px, `2xl` 22px). Số liệu tài chính và bảng dùng `tabular-nums`.
- **Mật độ:** Mặc định `compact` (điều khiển 28 / 32 / 40px, dòng bảng 36px, chữ bảng 13px); chuyển sang `comfortable` (32 / 36 / 44px, dòng bảng 44px, chữ bảng 14px) bằng thuộc tính `data-density="comfortable"`.
- **Hình khối và đổ bóng:** Viền 1px rõ nét, bo góc nhỏ (`rounded-md` cho điều khiển, `rounded-lg` cho lớp nổi). Khối tĩnh phẳng, chỉ lớp nổi dùng đổ bóng nhẹ.

## Quy tắc riêng (DS-WS)

Mọi quy tắc chung trong `core/RULES.md` (`DS-CORE-01..62`) mặc định có hiệu lực. Bổ sung 17 quy tắc dành riêng cho `workspace`:

- **DS-WS-01** Mật độ mặc định là `compact`; dùng `comfortable` cho người dùng ít thao tác dữ liệu hoặc màn hình cảm ứng; chuyển mật độ bằng thuộc tính `data-density`, không đổi class từng component. Kiểm bằng: review.
- **DS-WS-02** Mỗi vùng giao diện (toolbar, form, dialog) chỉ có tối đa một nút biến thể `primary`. Kiểm bằng: review.
- **DS-WS-03** Phân tầng bố cục bằng sắc độ nền và đường kẻ 1px `border`; khối tĩnh không đổ bóng, `shadow-md`/`shadow-lg` chỉ dùng cho popover, menu, dialog, sheet và toast. Kiểm bằng: review.
- **DS-WS-04** Chữ giao diện mặc định dùng `text-sm`; tiêu đề trang dùng `text-xl` hoặc `text-2xl` kèm `font-semibold`; mỗi vùng dùng tối đa 3 cỡ chữ; số liệu bật `tabular-nums` và căn phải trong bảng. Kiểm bằng: review.
- **DS-WS-05** Bảng dữ liệu dùng chiều cao dòng `h-row`, cỡ chữ `text-table` và header nền `surface-muted`; bảng rộng cuộn ngang trong khung chứa có thể nhận focus bàn phím. Kiểm bằng: review, e2e.
- **DS-WS-06** Trạng thái bản ghi luôn hiển thị bằng `Badge` có chữ mô tả rõ ràng, không dùng riêng chấm màu. Kiểm bằng: review.
- **DS-WS-07** Hành động thường dùng cần có phím tắt hoặc truy cập được qua `Command` (`Ctrl`/`⌘`+`K`); phím tắt hiển thị thống nhất trong menu và tooltip. Kiểm bằng: review.
- **DS-WS-08** Dùng icon `lucide-react` cỡ `size-4` trong điều khiển; nút chỉ có icon bắt buộc dùng `IconButton` (có `aria-label`) kèm `Tooltip`. Kiểm bằng: review.
- **DS-WS-09** Chuyển động chỉ thay đổi màu sắc hoặc độ mờ với thời lượng ≤ `--ds-duration-normal`; không dùng hiệu ứng trang trí hay animation vào/ra cầu kỳ. Kiểm bằng: review.
- **DS-WS-10** Màn hình dựng trong App shell: thanh bên thu gọn được từ `md`, dưới `md` mở bằng `Sheet`; header có nút mở `Command`; trang con có breadcrumb; toolbar gồm `h1` và hành động (tối đa một nút `primary`). Kiểm bằng: review, e2e.
- **DS-WS-11** Chọn pattern theo đơn vị làm việc: bản ghi (khách hàng, công ty, hồ sơ) dùng `record`; việc có trạng thái và người phụ trách dùng `task`; tiền tệ và trạng thái thanh toán dùng `transaction`; không tự bố cục màn danh sách hay chi tiết mới khi đã có pattern. Kiểm bằng: review.
- **DS-WS-12** Bảng bản ghi sắp xếp bằng nút trong header có `aria-sort`; chọn nhiều hiện thanh hành động hàng loạt kèm số đã chọn; phím `↑`/`↓` chuyển tiêu điểm sang cùng cột ở dòng kề; xem nhanh bằng `Sheet`, mở trang chi tiết bằng liên kết `<a>`. Kiểm bằng: review, e2e.
- **DS-WS-13** Sửa tại chỗ trong bảng: `Enter` lưu, `Esc` hủy và trả tiêu điểm về nút kích hoạt; lỗi hiển thị ngay dưới ô nhập với `aria-invalid` và `aria-describedby`; lưu thành công báo bằng `toast`. Kiểm bằng: review, e2e.
- **DS-WS-14** Bảng kanban không dùng kéo thả làm cách duy nhất: đổi trạng thái qua menu trên thẻ (và `Select` ở trang chi tiết), kèm `toast` có nút "Hoàn tác". Kiểm bằng: review, e2e.
- **DS-WS-15** Biểu đồ lấy màu từ token (`--ds-action-primary`, `--ds-border`, `--ds-text-muted`), có tiêu đề, vùng vẽ `role="img"` kèm tóm tắt bằng chữ và bảng số liệu mở được; không truyền đạt thông tin chỉ qua tooltip hover. Kiểm bằng: review, e2e.
- **DS-WS-16** Mỗi view dữ liệu của pattern có đủ 5 trạng thái: loading (skeleton đúng bố cục, `aria-busy`), empty (nêu lý do và một hành động), error (nút "Thử lại"), không có quyền (nêu rõ thiếu quyền và cách xin), và success; toolbar cùng `h1` giữ nguyên ở mọi trạng thái. Kiểm bằng: review, e2e.
- **DS-WS-17** Trang chi tiết có header gồm tên, `Badge` trạng thái và hành động; lịch sử trạng thái là `<ol>` mới nhất ở trên với `<time dateTime>` cho từng mốc; ghi chú và bình luận thêm tại chỗ mà không rời trang. Kiểm bằng: review.

## Anti-pattern

- Đặt nhiều nút `primary` cạnh nhau trên cùng một thanh công cụ hoặc hộp thoại làm mất điểm nhấn hành động chính.
- Bọc mọi nhóm thông tin vào card có đổ bóng đậm thay vì chia khu vực bằng nền và viền 1px.
- Ghi đè cứng chiều cao nút hay dòng bảng (`h-10`, `py-3`) thay vì dùng token mật độ (`h-control-md`, `h-row`, `px-control-x`).
- Hiển thị trạng thái chỉ bằng một chấm tròn màu không có nhãn chữ đi kèm.
- Cắt cụt nhãn tiếng Việt dài trong nút hoặc tiêu đề cột mà không cho xuống dòng hoặc xem đầy đủ.

## Cài đặt

1. Cài gói font tự host và import ở điểm vào ứng dụng (ví dụ `main.tsx`):

```bash
npm install @fontsource-variable/inter
```

```ts
import '@fontsource-variable/inter';
```

2. Nạp `core/tokens/theme.css` và `systems/workspace/tokens.css` vào CSS gốc của sản phẩm.
3. Chọn mật độ bằng thuộc tính `data-density` trên `<html>` (hoặc trên một vùng riêng): không khai báo hoặc `data-density="compact"` cho mật độ gọn mặc định; `data-density="comfortable"` cho mật độ thoáng.
4. Chuyển chế độ tối bằng cách gắn class `dark` trên `<html>`.

## Pattern đi kèm

| Pattern | Trang demo | Khi nào dùng |
|---|---|---|
| `app-shell` | `patterns/app-shell` | Khung ứng dụng quản trị có thanh bên thu gọn, header, breadcrumb và bảng lệnh `Ctrl`/`⌘`+`K` |
| `record` | `patterns/record-list`, `patterns/record-detail` | Quản lý khách hàng, công ty, hồ sơ cần bảng nhiều cột, sửa tại chỗ và xem nhanh |
| `task` | `patterns/task-list`, `patterns/task-detail` | Theo dõi công việc, đầu việc có danh sách nhóm, bảng kanban, bộ lọc và trao đổi |
| `transaction` | `patterns/transaction-overview`, `patterns/transaction-detail` | Theo dõi đơn hàng, giao dịch, hóa đơn kèm chỉ số tổng quan, biểu đồ và lịch sử trạng thái |
