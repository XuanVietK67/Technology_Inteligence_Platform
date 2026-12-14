# Textarea

## Khi nào dùng

- Nhập văn bản nhiều dòng như ghi chú nội bộ, mô tả yêu cầu, lý do từ chối hoặc địa chỉ chi tiết.
- Luôn đặt bên trong `Field` để có nhãn hiển thị, gợi ý và lỗi.

## Props

- Kế thừa toàn bộ thuộc tính chuẩn của `<textarea>` (`rows`, `placeholder`, `disabled`, `readOnly`, `aria-invalid`, `aria-describedby`).
- Mặc định bật `resize-y` để người dùng kéo giãn theo chiều dọc mà không phá bố cục ngang.

## A11y

- Tự mang vòng focus `focus-visible:outline-2 outline-offset-2 outline-focus-ring`.
- Hỗ trợ `aria-invalid="true"` (viền `status-danger`) và nối `aria-describedby` từ `Field`.

## Không nên

- Dùng `Textarea` cho giá trị một dòng như email hay mã số.
- Tắt nhãn hiển thị hoặc dùng `resize` hai chiều gây tràn khung ở màn hình hẹp.
