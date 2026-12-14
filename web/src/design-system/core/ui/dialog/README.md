# Dialog & AlertDialog

## Khi nào dùng

- Dùng `Dialog` cho biểu mẫu ngắn hoặc tác vụ phụ cần tập trung mà không rời trang hiện tại.
- Dùng `AlertDialog` (`alert-dialog.tsx`) khi xác nhận hành động xóa hoặc không thể hoàn tác (`DS-CORE-60`).

## Props

- `DialogContent`: `size?: 'sm' | 'md' | 'lg'` (mặc định `'md'`), `showCloseButton?: boolean` (mặc định `true`), `closeLabel?: string` (mặc định theo locale đã cài).
- `AlertDialogContent`: `size?: 'sm' | 'md' | 'lg'` (mặc định `'sm'`).
- `AlertDialogAction`: nhận `variant` và `size` của `Button` (mặc định `variant="danger"`).
- `AlertDialogCancel`: nhận `variant` và `size` của `Button` (mặc định `variant="outline"`).

## A11y

- Khóa focus bên trong khi mở; phím `Esc` đóng hộp thoại và trả focus về nút mở (`DS-CORE-32`).
- Luôn có `DialogTitle` / `AlertDialogTitle` và `DialogDescription` (hoặc đặt `aria-describedby={undefined}`).
- `AlertDialog` tự động đặt focus ban đầu vào nút `AlertDialogCancel` ("Hủy") để tránh xác nhận nhầm (`DS-CORE-62`).
- Nút đóng (nhãn mặc định theo locale đã cài) hiển thị ở góc trên phải nhưng đứng cuối thứ tự Tab theo chủ ý, để focus ban đầu rơi vào trường đầu tiên thay vì nút đóng.
- Trên màn hình 390px, hộp thoại cách hai mép bằng `inset-x-4`, không gây cuộn ngang.

## Không nên

- Dùng `window.confirm`, `alert` hoặc `prompt` thay cho `AlertDialog` (`DS-CORE-60`).
- Mở `AlertDialog` cho hành động có thể hoàn tác — hãy thực thi ngay kèm `Toast` có nút "Hoàn tác" (`DS-CORE-61`).
- Bỏ nhãn mô tả hậu quả hoặc dùng nhãn chung chung như "Xác nhận" thay vì nêu rõ đối tượng.
