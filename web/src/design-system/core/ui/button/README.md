# Button

## Khi nào dùng

- Kích hoạt hành động trực tiếp trên trang, biểu mẫu hoặc hộp thoại (lưu, tạo mới, xuất dữ liệu, xóa).
- Dùng `asChild` khi cần giữ giao diện nút nhưng ngữ nghĩa là liên kết (`<a href>`).

## Props

- `variant`: `'primary' | 'secondary' | 'outline' | 'ghost' | 'danger'` (mặc định `'primary'`).
- `size`: `'sm' | 'md' | 'lg'` (mặc định `'md'`, chiều cao theo token mật độ).
- `loading`: `boolean` — vô hiệu nút, gắn `aria-busy="true"`, hiển thị biểu tượng tải và giữ nguyên nhãn. Không áp dụng khi dùng `asChild` (liên kết); không dùng hai prop này cùng lúc.
- `asChild`: `boolean` — gộp class vào phần tử con qua Radix Slot.
- `type`: mặc định `'button'` để tránh gửi nhầm form.

## A11y

- Tự mang vòng focus `focus-visible:outline-2 outline-offset-2 outline-focus-ring`.
- Chiều cao tối thiểu lấy từ `min-h-control-*` (≥ 28px), chữ tự xuống dòng khi nhãn dài.
- Icon bên trong phải gắn `aria-hidden="true"`.

## Không nên

- Đặt nhiều hơn một nút `primary` trong cùng một vùng thao tác (`DS-WS-02`).
- Dùng `Button` cho điều hướng thuần khiết mà không có `asChild` bọc `<a>`.
- Đặt nhãn chung chung như "Đồng ý" hay "OK" thay vì bắt đầu bằng động từ cụ thể.
- Dùng `loading` cùng lúc với `asChild` (trạng thái tải không áp dụng cho liên kết).
