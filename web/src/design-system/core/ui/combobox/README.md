# Combobox

## Khi nào dùng

- Chọn một giá trị từ danh sách dài (thường từ 7 mục trở lên) cần lọc nhanh bằng từ khóa tiếng Việt không dấu.
- Bọc trong `Field` để tự động nối nhãn `<label htmlFor>`, gợi ý và thông báo lỗi.

## Props

- `options`: `{ value: string; label: string; disabled?: boolean; keywords?: string[] }[]`.
- `value`, `onValueChange`: giá trị đang chọn và hàm cập nhật.
- `placeholder`, `searchPlaceholder`, `emptyText`: nhãn giữ chỗ, ô tìm kiếm và trạng thái rỗng.
- `size`: `'sm' | 'md'` (mặc định `'md'`).
- `id`, `disabled`, `required`, `aria-invalid`, `aria-describedby`, `aria-labelledby`, `aria-label`.

## A11y

- Nút mở gắn `role="combobox"`, `aria-expanded` và `aria-controls`; bật danh sách bằng `Enter`/`Space`, lọc ngay không dấu qua `viFilter`, chọn bằng `Enter` và đóng bằng `Esc`.
- Khung danh sách tự khớp chiều rộng nút mở (`w-(--radix-popover-trigger-width)`).
- Nút mở và ô tìm kiếm đều tự mang vòng focus `focus-visible:outline-2 outline-offset-2 outline-focus-ring`.

## Không nên

- Dùng `Combobox` cho danh sách chỉ 2–5 mục cố định — hãy dùng `Select` hoặc `Radio`.
- Bỏ nhãn `Field` và chỉ dùng `placeholder` làm tên trường (`DS-CORE-20`).
- Bỏ `emptyText` hoặc để tiếng Anh mặc định.
