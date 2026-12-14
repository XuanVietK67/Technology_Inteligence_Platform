# Toast

## Khi nào dùng

- Phản hồi nhanh kết quả của hành động bất đồng bộ (`DS-CORE-14`) như lưu thành công hoặc lỗi tạm thời.
- Xác nhận hành động có thể hoàn tác kèm nút "Hoàn tác" thay vì mở hộp thoại hỏi lại (`DS-CORE-61`).

## Props

- `Toaster` (`toaster.tsx`): đặt một lần ở gốc ứng dụng; mặc định `containerAriaLabel` và `closeButtonAriaLabel` theo locale đã cài, `position="bottom-right"`, `unstyled` kết hợp class token.
- `toast` (`toast.ts`): gọi `toast(msg, opts)`, `toast.success(...)`, `toast.error(...)`, `toast.warning(...)`, `toast.info(...)`; truyền `action: { label, onClick }` cho nút thao tác nhanh (khi có `action` và không truyền `duration`, tự mặc định `duration` là `10000`ms).

## A11y

- Vùng thông báo có nhãn mặc định theo locale đã cài (`containerAriaLabel`) và công bố qua live region.
- Toast có `action` (như nút "Hoàn tác") hiển thị mặc định 10 giây (`10000`ms) để người dùng bàn phím và trình đọc màn hình có đủ thời gian thao tác.
- Từng toast và các nút hành động, hủy, đóng đều tự mang `focus-visible:outline-2 outline-offset-2 outline-focus-ring` qua `toastOptions.classNames`.
- Mỗi loại trạng thái đều kết hợp biểu tượng và chữ rõ nghĩa, không truyền đạt chỉ bằng màu (`DS-CORE-35`).

## Không nên

- Dùng `Toast` cho lỗi kiểm tra hợp lệ biểu mẫu — hãy hiển thị lỗi trực tiếp dưới trường qua `Field` (`DS-CORE-21`).
- Dùng `Toast` cho hành động xóa không thể hoàn tác — hãy xác nhận bằng `AlertDialog` (`DS-CORE-60`).
- Đặt nội dung dài hoặc nhiều liên kết khiến người dùng không kịp đọc trước khi tự ẩn.
