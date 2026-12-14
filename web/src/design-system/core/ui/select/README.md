# Select

## Khi nào dùng

- Chọn một giá trị từ tập lựa chọn cố định, ngắn gọn (thường 4–10 mục) không cần tìm kiếm.
- Luôn bọc bằng `Field` để nối `<label htmlFor>`, gợi ý và thông báo lỗi (`DS-CORE-20`).

## Props

- `Select`: `value`, `defaultValue`, `onValueChange`, `disabled`, `required`, `name`.
- `SelectTrigger`: `size?: 'sm' | 'md'` (mặc định `'md'`), nhận `id`, `aria-invalid`, `aria-describedby`.
- `SelectContent`: `position?: 'popper' | 'item-aligned'` (mặc định `'popper'`), `sideOffset` (mặc định `4`).
- `SelectValue`, `SelectGroup`, `SelectLabel`, `SelectItem`, `SelectSeparator`.

## A11y

- `SelectTrigger` gắn `role="combobox"`, hỗ trợ mở bằng `Enter`/`Space`/`ArrowDown`, di chuyển mục bằng phím mũi tên, chọn bằng `Enter` và đóng bằng `Esc`.
- Nút kích hoạt tự mang `focus-visible:outline-2 outline-offset-2 outline-focus-ring` và viền `status-danger` khi `aria-invalid="true"`.
- Tách `required` từ `Field` lên `<Select required={required}>` thay vì gắn trực tiếp lên thẻ `<button>`.

## Không nên

- Dùng `Select` cho danh sách quá dài cần gõ lọc — hãy dùng `Combobox`.
- Dùng `Select` khi chỉ có 2–3 lựa chọn nên thấy hết ngay — hãy dùng `Radio`.
- Bỏ `<label>` và dựa vào `placeholder` để giải thích ý nghĩa trường.
