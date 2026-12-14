# Input

## Khi nào dùng

- Nhập dữ liệu một dòng như họ tên, email, số điện thoại, mã đơn hàng hoặc từ khóa tìm kiếm.
- Luôn đặt bên trong `Field` để gắn nhãn, gợi ý và thông báo lỗi.

## Props

- `size`: `'sm' | 'md' | 'lg'` (mặc định `'md'`, lấy chiều cao và đệm ngang từ token mật độ).
- Kế thừa mọi thuộc tính chuẩn của `<input>` (`type`, `value`, `defaultValue`, `disabled`, `readOnly`, `aria-invalid`, `aria-describedby`).

## A11y

- Tự mang vòng focus `focus-visible:outline-2 outline-offset-2 outline-focus-ring`.
- Khi `aria-invalid="true"`, viền tự chuyển sang `border-status-danger`.
- Không dùng `placeholder` thay cho `<label>` (`DS-CORE-20`).

## Không nên

- Dùng `Input` cho nội dung dài nhiều dòng (hãy dùng `Textarea`).
- Khóa cứng chiều cao hoặc đệm ngang bằng class cố định thay vì dùng `size`.
