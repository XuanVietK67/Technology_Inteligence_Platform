# Table

## Khi nào dùng

- Hiển thị danh sách bản ghi nhiều cột để so sánh, tra cứu và chọn hàng loạt trong màn hình quản trị, CRM, tài chính (`DS-WS-05`).

## Props

- `Table`: bắt buộc `label: string` (làm `aria-label` cho khung cuộn ngang); hỗ trợ `wrapperClassName`.
- `TableHeader`, `TableBody`, `TableFooter`, `TableRow` (hỗ trợ `data-state="selected"`), `TableCaption`.
- `TableHead`, `TableCell`: prop `numeric?: boolean` để căn phải và bật `tabular-nums`.

## A11y

- Khung cuộn `overflow-x-auto` gắn `role="region"`, `tabIndex={0}`, `aria-label={label}` và vòng focus rõ để người dùng bàn phím cuộn bảng rộng (`DS-CORE-40`, `DS-WS-05`).
- Tiêu đề cột dùng `<th scope="col">` và cho phép xuống dòng với nhãn tiếng Việt dài.

## Không nên

- Để bảng tràn gây cuộn ngang cả trang ở 390px.
- Bỏ qua trạng thái loading, empty và error khi tải dữ liệu (`DS-CORE-10`).
