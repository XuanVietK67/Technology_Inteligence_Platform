# Checkbox

## Khi nào dùng

- Cho phép người dùng chọn một hoặc nhiều tùy chọn độc lập, hoặc chọn hàng loạt trong bảng dữ liệu (hỗ trợ trạng thái `indeterminate`).

## Props

- Kế thừa `Checkbox.Root` của Radix UI: `checked` (`boolean | 'indeterminate'`), `defaultChecked`, `onCheckedChange`, `disabled`, `required`, `id`, `aria-invalid`, `aria-describedby`.

## A11y

- Vùng bấm gốc rộng `size-6` (24×24px) bọc ô hiển thị 16×16px, đạt WCAG 2.5.8 (`DS-CORE-34`).
- Phím `Space` bật/tắt trạng thái; tự mang vòng focus `focus-visible:outline-2 outline-offset-2 outline-focus-ring`.
- Luôn đi kèm `<label htmlFor>` gắn với `id` của hộp kiểm.

## Không nên

- Dùng `Checkbox` cho tùy chọn loại trừ lẫn nhau (hãy dùng `RadioGroup`).
- Dùng `Checkbox` cho công tắc có hiệu lực tức thì không cần nút lưu (hãy dùng `Switch`).
