# Skeleton

## Khi nào dùng

- Giữ nguyên bố cục giao diện trong lúc chờ tải dữ liệu bảng, danh sách hoặc thẻ thông tin (`DS-CORE-11`).

## Props

- Kế thừa thuộc tính của `<div>`; dùng class kích thước và bo góc (`h-4`, `w-32`, `rounded-full`) khớp với nội dung thật.

## A11y

- Mỗi phần tử `Skeleton` gắn `aria-hidden="true"` để tránh trình đọc màn hình đọc phần tử trang trí.
- Vùng chứa đang tải cần gắn `aria-busy="true"` kèm một thông báo `<span className="sr-only">Đang tải</span>`.
- Tôn trọng `prefers-reduced-motion` bằng `motion-reduce:animate-none` để dừng `animate-pulse`.

## Không nên

- Để màn hình trắng hoặc thay đổi chiều cao khối gây nhảy layout khi dữ liệu tải xong.
- Lạm dụng cho hành động ngắn dưới 200ms hoặc nút đang gửi (dùng `Button loading`).
