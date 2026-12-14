# Pagination

## Khi nào dùng

- Điều hướng từng trang dữ liệu tại chỗ phía dưới bảng hoặc danh sách dài.

## Props

- `page`: `number` — số trang hiện tại (bắt đầu từ `1`).
- `pageCount`: `number` — tổng số trang.
- `onPageChange`: `(page: number) => void` — hàm gọi khi người dùng chuyển trang.

## A11y

- Đặt trong `<nav>` có `aria-label` theo locale đã cài (`Phân trang` / `Pagination`).
- Nút trang trước / trang sau có `aria-label` theo locale đã cài và tự vô hiệu ở trang đầu và trang cuối.
- Mỗi nút số có `aria-label` theo locale đã cài (`Trang N` / `Page N`); trang đang chọn có `aria-current="page"`; dấu `…` gắn `aria-hidden="true"`.

## Không nên

- Thay đổi số lượng ô trang giữa các bước gây nhảy bố cục (thành phần luôn cố định 7 ô khi `pageCount > 7`).
- Dùng cho tải vô hạn (infinite scroll) hoặc luồng nhiều bước (wizard).
