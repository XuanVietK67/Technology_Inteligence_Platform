# IconButton

## Khi nào dùng

- Nút chỉ có biểu tượng trên thanh công cụ, dòng bảng, nút đóng hộp thoại hoặc thao tác phụ gọn.
- Kết hợp với `Tooltip` trên giao diện thực tế để người dùng nhận rõ chức năng (`DS-WS-08`).

## Props

- `aria-label`: `string` (bắt buộc ở mức kiểu TypeScript) — mô tả hành động bằng tiếng Việt.
- `variant`: `'ghost' | 'outline' | 'secondary' | 'danger'` (mặc định `'ghost'`).
- `size`: `'sm' | 'md' | 'lg'` (mặc định `'md'`, kích thước vuông `size-control-*`).
- Kế thừa các prop còn lại của `Button` (`disabled`, `loading`, `onClick`, `type`).

## A11y

- Ép kiểu bắt buộc `aria-label` để đáp ứng `DS-CORE-33`.
- Vùng bấm vuông tối thiểu `size-control-sm` (≥ 28×28px), đạt WCAG 2.5.8 (`DS-CORE-34`).
- Biểu tượng con phải đặt `aria-hidden="true"`.

## Không nên

- Dùng cho hành động chính có đủ chỗ hiển thị nhãn chữ.
- Truyền `aria-label` rỗng hoặc không bắt đầu bằng động từ mô tả hành động.
