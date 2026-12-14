# Avatar

## Khi nào dùng

- Đại diện cho người dùng, người phụ trách hoặc khách hàng trong bảng dữ liệu, bình luận và thanh tiêu đề.

## Props

- `name`: `string` — họ tên đầy đủ, dùng làm `aria-label` (với `role="img"`) và sinh chữ viết tắt tiếng Việt (`getInitials`) khi chưa có ảnh.
- `src?`: `string` — đường dẫn ảnh đại diện (tùy chọn).
- `size`: `'sm' | 'md' | 'lg'` (mặc định `'md'`).
- `aria-hidden?`: `boolean` — truyền `aria-hidden` khi ảnh đại diện đứng cạnh tên đã hiển thị để tránh lặp tên truy cập.

## A11y

- Root đặt `role="img"` và `aria-label={name}`; fallback chữ viết tắt đặt `aria-hidden="true"` để không lọt vào tên truy cập, nền trung tính đạt tương phản ≥ 4.5:1.
- Khi đứng cạnh tên hiển thị (trong nút, liên kết hoặc dòng danh sách), truyền `aria-hidden` cho `Avatar` và giữ chữ tên làm nhãn chính.

## Không nên

- Hiển thị `Avatar` một mình thay cho tên người dùng trong bảng cần tra cứu.
- Gán nhiều màu nền trang trí ngẫu nhiên làm mất độ tương phản chữ.
