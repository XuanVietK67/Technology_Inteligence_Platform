# DropdownMenu

## Khi nào dùng

- Gom các hành động phụ theo ngữ cảnh (sửa, nhân bản, xóa, bật/tắt cột) sau một nút kích hoạt để giữ thanh công cụ gọn.
- Dùng `variant="danger"` và tách bằng `DropdownMenuSeparator` cho hành động nguy hiểm.

## Props

- `DropdownMenu`, `DropdownMenuTrigger`, `DropdownMenuContent` (`align`, `sideOffset`).
- `DropdownMenuItem`: `variant?: 'default' | 'danger'`, `inset?: boolean`, `disabled`, `onSelect`.
- `DropdownMenuCheckboxItem`, `DropdownMenuRadioGroup`, `DropdownMenuRadioItem`, `DropdownMenuLabel`, `DropdownMenuSeparator`, `DropdownMenuShortcut`, `DropdownMenuSub`.

## A11y

- Mở bằng `Enter`, `Space` hoặc `ArrowDown` trên nút mở; focus tự chuyển vào mục đầu tiên khi mở bằng bàn phím.
- Điều hướng bằng `ArrowUp` / `ArrowDown`, chọn bằng `Enter` / `Space`, đóng bằng `Esc` và trả focus về nút mở (`DS-CORE-32`).
- Nhãn phím tắt đặt trong `DropdownMenuShortcut` đạt tương phản trên cả nền thường và nền `surface-hover`.

## Không nên

- Dùng `DropdownMenu` để chọn giá trị cho một trường trong form — hãy dùng `Select` hoặc `Combobox`.
- Thực thi hành động xóa ngay không xác nhận khi bấm mục `danger` — hãy mở `AlertDialog` (`DS-CORE-60`).
- Ẩn hành động chính duy nhất của màn hình vào trong menu thả xuống.
