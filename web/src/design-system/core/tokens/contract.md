# Hợp đồng token (Token Contract)

Mọi design system trong `systems/<id>/tokens.css` phải định nghĩa đầy đủ các biến CSS với tiền tố `--ds-` dưới đây trong `:root`, và định nghĩa lại mọi token có cột **Theo theme = `có`** trong `.dark`. Các component trong `core/ui` và ứng dụng chỉ được sử dụng những token thuộc hợp đồng này.

## Quy ước giá trị

- Token nhóm `color`: phải dùng màu literal (`#hex`, `rgb()`, `hsl()`, `oklch()`) hoặc `var(--...)` tham chiếu tới màu literal trong cùng file `tokens.css`. Không dùng `color-mix()`, `light-dark()` hay cú pháp màu tương đối `oklch(from …)` để đảm bảo công cụ `check-ds` tính tương phản chính xác.
- Token nhóm `shadow`: không bắt buộc định nghĩa lại trong `.dark` nhưng system có thể ghi đè để đổ bóng phù hợp nền tối.
- Bảng dưới đây được `scripts/contract.mjs` đọc trực tiếp; giữ nguyên cấu trúc tiêu đề và cột.

## Token

| Token | Nhóm | Theo theme | Dùng cho |
|---|---|---|---|
| `--ds-surface` | color | có | Nền trang chính |
| `--ds-surface-raised` | color | có | Nền nổi (card, popover, dialog) |
| `--ds-surface-muted` | color | có | Nền vùng phụ, header bảng |
| `--ds-surface-hover` | color | có | Nền khi hover item, ghost button |
| `--ds-surface-selected` | color | có | Nền dòng đang chọn, mục sidebar đang mở |
| `--ds-surface-inverse` | color | có | Nền đảo ngược (tooltip) |
| `--ds-text` | color | có | Chữ chính |
| `--ds-text-muted` | color | có | Chữ phụ, mô tả |
| `--ds-text-link` | color | có | Liên kết |
| `--ds-text-inverse` | color | có | Chữ trên nền đảo ngược |
| `--ds-border` | color | có | Đường chia, viền nhẹ |
| `--ds-border-strong` | color | có | Viền điều khiển (input, checkbox, select) |
| `--ds-focus-ring` | color | có | Vòng focus bàn phím |
| `--ds-overlay` | color | có | Nền mờ sau dialog (được phép trong suốt) |
| `--ds-action-primary` | color | có | Nền nút chính, checkbox, track switch |
| `--ds-action-primary-hover` | color | có | Nền nút chính khi hover |
| `--ds-action-primary-text` | color | có | Chữ trên nút chính |
| `--ds-action-secondary` | color | có | Nền nút phụ |
| `--ds-action-secondary-hover` | color | có | Nền nút phụ khi hover |
| `--ds-action-secondary-text` | color | có | Chữ trên nút phụ |
| `--ds-action-danger` | color | có | Nền nút hành động nguy hiểm |
| `--ds-action-danger-hover` | color | có | Nền nút nguy hiểm khi hover |
| `--ds-action-danger-text` | color | có | Chữ trên nút nguy hiểm |
| `--ds-status-success` | color | có | Chữ và icon trạng thái thành công |
| `--ds-status-success-surface` | color | có | Nền trạng thái thành công |
| `--ds-status-warning` | color | có | Chữ và icon trạng thái cảnh báo |
| `--ds-status-warning-surface` | color | có | Nền trạng thái cảnh báo |
| `--ds-status-danger` | color | có | Chữ và icon trạng thái lỗi |
| `--ds-status-danger-surface` | color | có | Nền trạng thái lỗi |
| `--ds-status-info` | color | có | Chữ và icon trạng thái thông tin |
| `--ds-status-info-surface` | color | có | Nền trạng thái thông tin |
| `--ds-font-sans` | type | không | Font chữ giao diện |
| `--ds-font-mono` | type | không | Font chữ đơn cách (mã, số liệu) |
| `--ds-font-size-xs` | type | không | Cỡ chữ rất nhỏ |
| `--ds-font-size-sm` | type | không | Cỡ chữ nhỏ |
| `--ds-font-size-base` | type | không | Cỡ chữ cơ bản |
| `--ds-font-size-lg` | type | không | Cỡ chữ lớn |
| `--ds-font-size-xl` | type | không | Cỡ tiêu đề phụ |
| `--ds-font-size-2xl` | type | không | Cỡ tiêu đề mục |
| `--ds-font-size-3xl` | type | không | Cỡ tiêu đề trang |
| `--ds-leading-xs` | type | không | Chiều cao dòng cho cỡ xs |
| `--ds-leading-sm` | type | không | Chiều cao dòng cho cỡ sm |
| `--ds-leading-base` | type | không | Chiều cao dòng cho cỡ base |
| `--ds-leading-lg` | type | không | Chiều cao dòng cho cỡ lg |
| `--ds-leading-xl` | type | không | Chiều cao dòng cho cỡ xl |
| `--ds-leading-2xl` | type | không | Chiều cao dòng cho cỡ 2xl |
| `--ds-leading-3xl` | type | không | Chiều cao dòng cho cỡ 3xl |
| `--ds-spacing` | spacing | không | Đơn vị khoảng cách gốc (mặc định 0.25rem) |
| `--ds-radius-sm` | radius | không | Bo góc nhỏ |
| `--ds-radius-md` | radius | không | Bo góc mặc định cho điều khiển |
| `--ds-radius-lg` | radius | không | Bo góc cho card và dialog |
| `--ds-radius-xl` | radius | không | Bo góc lớn cho khối nổi bật |
| `--ds-shadow-sm` | shadow | không | Đổ bóng nhẹ |
| `--ds-shadow-md` | shadow | không | Đổ bóng cho card, dropdown |
| `--ds-shadow-lg` | shadow | không | Đổ bóng cho dialog, drawer |
| `--ds-duration-fast` | motion | không | Thời lượng chuyển động nhanh |
| `--ds-duration-normal` | motion | không | Thời lượng chuyển động tiêu chuẩn |
| `--ds-ease-standard` | motion | không | Đường cong chuyển động chuẩn |
| `--ds-control-h-sm` | density | không | Chiều cao điều khiển nhỏ |
| `--ds-control-h-md` | density | không | Chiều cao điều khiển mặc định |
| `--ds-control-h-lg` | density | không | Chiều cao điều khiển lớn |
| `--ds-row-h` | density | không | Chiều cao dòng bảng và danh sách |
| `--ds-control-px` | density | không | Đệm ngang điều khiển (Input, Textarea, Select, Combobox, Button md, ô bảng) |
| `--ds-font-size-table` | density | không | Cỡ chữ ô bảng dữ liệu |
| `--ds-content-max-w` | layout | không | Chiều rộng tối đa vùng nội dung |
| `--ds-header-h` | layout | không | Chiều cao thanh tiêu đề |
| `--ds-sidebar-w` | layout | không | Chiều rộng thanh điều hướng bên |

## Cặp tương phản

| Chữ hoặc viền | Nền | Tối thiểu |
|---|---|---|
| `--ds-text` | `--ds-surface` | 4.5 |
| `--ds-text` | `--ds-surface-raised` | 4.5 |
| `--ds-text` | `--ds-surface-muted` | 4.5 |
| `--ds-text` | `--ds-surface-hover` | 4.5 |
| `--ds-text` | `--ds-surface-selected` | 4.5 |
| `--ds-text-muted` | `--ds-surface` | 4.5 |
| `--ds-text-muted` | `--ds-surface-raised` | 4.5 |
| `--ds-text-muted` | `--ds-surface-muted` | 4.5 |
| `--ds-text-muted` | `--ds-surface-hover` | 4.5 |
| `--ds-text-link` | `--ds-surface` | 4.5 |
| `--ds-text-link` | `--ds-surface-raised` | 4.5 |
| `--ds-text-link` | `--ds-surface-muted` | 4.5 |
| `--ds-text-inverse` | `--ds-surface-inverse` | 4.5 |
| `--ds-action-primary-text` | `--ds-action-primary` | 4.5 |
| `--ds-action-primary-text` | `--ds-action-primary-hover` | 4.5 |
| `--ds-action-secondary-text` | `--ds-action-secondary` | 4.5 |
| `--ds-action-secondary-text` | `--ds-action-secondary-hover` | 4.5 |
| `--ds-action-danger-text` | `--ds-action-danger` | 4.5 |
| `--ds-action-danger-text` | `--ds-action-danger-hover` | 4.5 |
| `--ds-status-success` | `--ds-surface` | 4.5 |
| `--ds-status-success` | `--ds-surface-raised` | 4.5 |
| `--ds-status-success` | `--ds-status-success-surface` | 4.5 |
| `--ds-text` | `--ds-status-success-surface` | 4.5 |
| `--ds-status-warning` | `--ds-surface` | 4.5 |
| `--ds-status-warning` | `--ds-surface-raised` | 4.5 |
| `--ds-status-warning` | `--ds-status-warning-surface` | 4.5 |
| `--ds-text` | `--ds-status-warning-surface` | 4.5 |
| `--ds-status-danger` | `--ds-surface` | 4.5 |
| `--ds-status-danger` | `--ds-surface-raised` | 4.5 |
| `--ds-status-danger` | `--ds-status-danger-surface` | 4.5 |
| `--ds-text` | `--ds-status-danger-surface` | 4.5 |
| `--ds-status-info` | `--ds-surface` | 4.5 |
| `--ds-status-info` | `--ds-surface-raised` | 4.5 |
| `--ds-status-info` | `--ds-status-info-surface` | 4.5 |
| `--ds-text` | `--ds-status-info-surface` | 4.5 |
| `--ds-border-strong` | `--ds-surface` | 3 |
| `--ds-border-strong` | `--ds-surface-raised` | 3 |
| `--ds-border-strong` | `--ds-surface-muted` | 3 |
| `--ds-focus-ring` | `--ds-surface` | 3 |
| `--ds-focus-ring` | `--ds-surface-raised` | 3 |
| `--ds-focus-ring` | `--ds-surface-muted` | 3 |
| `--ds-action-primary` | `--ds-surface` | 3 |

## Mật độ

- `:root` là mật độ `compact` (mặc định).
- System hỗ trợ hai mật độ định nghĩa lại mọi token nhóm `density` (`--ds-control-h-sm`, `--ds-control-h-md`, `--ds-control-h-lg`, `--ds-row-h`, `--ds-control-px`, `--ds-font-size-table`) trong khối `[data-density="comfortable"]`; system chỉ có một mật độ bỏ khối này.
- Khối `[data-density="comfortable"]` đặt sau `:root` (cùng độ ưu tiên selector).
- Đặt kèm khối `[data-density="compact"]` ngay sau khối `comfortable` (lặp lại 6 giá trị density của `:root`) để vùng `data-density="compact"` lồng trong trang `comfortable` lấy lại đúng giá trị compact.
- Product đặt thuộc tính `data-density="compact"` hoặc `data-density="comfortable"` trên `<html>` hoặc trên một vùng giao diện cụ thể.
