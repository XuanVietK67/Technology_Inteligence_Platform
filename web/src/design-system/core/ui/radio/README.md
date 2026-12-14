# Radio

## Khi nào dùng

- Cho phép người dùng chọn duy nhất một giá trị trong danh sách ngắn (thường 2–5 lựa chọn) cần nhìn thấy toàn bộ cùng lúc.

## Props

- `RadioGroup`: kế thừa `RadioGroup.Root` của Radix UI (`value`, `defaultValue`, `onValueChange`, `disabled`, `aria-labelledby`).
- `RadioGroupItem`: kế thừa `RadioGroup.Item` (`value`, `id`, `disabled`, `aria-invalid`).

## A11y

- Nhóm `RadioGroup` phải có nhãn truy cập bằng `aria-labelledby` (hoặc `aria-label`).
- Mỗi `RadioGroupItem` có vùng bấm `size-6` (24×24px) đạt `DS-CORE-34`, đi kèm `<label htmlFor>`.
- Điều hướng bằng phím mũi tên (`ArrowDown`/`ArrowUp`) đổi lựa chọn và giữ vòng focus rõ.

## Không nên

- Dùng cho danh sách dài quá 5 mục (hãy dùng `Select` hoặc `Combobox`).
- Cho phép bỏ chọn toàn bộ nhóm sau khi đã có lựa chọn mặc định.
