# EmptyState

## Khi nào dùng

- Hiển thị khi bảng, danh sách hoặc trang tìm kiếm chưa có dữ liệu hoặc không có kết quả khớp bộ lọc (`DS-CORE-12`).

## Props

- `icon?`: `ReactNode` — biểu tượng minh họa nhẹ (gắn `aria-hidden="true"`).
- `title`: `string` — tiêu đề ngắn giải thích trạng thái trống.
- `description`: `string` — mô tả ngắn vì sao trống và bước tiếp theo.
- `action?`: `ReactNode` — một nút hành động chính rõ ràng (ví dụ "Tạo khách hàng", "Xóa bộ lọc").

## A11y

- Dùng thẻ ngữ nghĩa `<section aria-label={title}>` để phân vùng rõ ràng.
- Không nhảy cấp tiêu đề khi lồng dưới `h1` hoặc `h2` của trang.

## Không nên

- Để trạng thái trống mà không giải thích nguyên nhân hoặc không có hành động khôi phục.
- Nhồi nhiều nút hành động cạnh tranh nhau trong cùng một khối trống.
