# Record (`record`)

## Khi nào dùng

- Dùng cho thực thể dạng hồ sơ, danh bạ hoặc danh mục có nhiều thuộc tính cần so sánh theo cột (khách hàng, công ty, nhà cung cấp).
- Dùng khi người dùng cần vừa tra cứu nhanh trên bảng (xem nhanh bằng Sheet, sửa tại chỗ) vừa mở trang chi tiết nhiều tab.

## Cấu thành

- **Danh sách (`record-list.tsx`):** thanh công cụ (`h1` "Khách hàng" + nút `primary` "Tạo khách hàng"), ô tìm có `<label>` "Tìm khách hàng", thanh hành động hàng loạt, `Table` 8 cột, `Sheet` xem nhanh và `AlertDialog` xác nhận xóa.
- **Chi tiết (`record-detail.tsx`):** breadcrumb "Khách hàng" › tên, tiêu đề kèm `Avatar` và `Badge` trạng thái, nút "Sửa thông tin" (`Dialog`), menu "Thao tác khác" ("Xóa khách hàng" → `AlertDialog`), `Tabs` ("Tổng quan", "Đơn hàng", "Hoạt động") và cột tóm tắt.
- **Tiện ích (`record-utils.ts`):** `isValidPhone`, `sortCustomers` (so tên bằng `compareVi`), nhãn và biến thể trạng thái.

## Hành vi

- Tìm kiếm lọc theo tên qua `normalizeVi` (gõ không dấu); sắp xếp cột "Khách hàng", "Doanh thu", "Ngày tạo" đổi xen kẽ `ascending` / `descending` qua `aria-sort`.
- Chọn nhiều dòng hiện thanh hàng loạt ("Đã chọn N khách hàng" + nút `danger` "Xóa N khách hàng") xác nhận bằng `AlertDialog` (tiêu điểm đầu ở "Hủy") rồi báo `toast`.
- Bấm tên khách hàng mở `Sheet` xem nhanh có link "Mở trang chi tiết"; đóng bằng `Esc` trả tiêu điểm về nút tên.
- Cột "Số điện thoại" hỗ trợ sửa tại chỗ: `Enter` lưu (kiểm `isValidPhone`, lỗi hiện ngay dưới kèm `aria-invalid`, lưu xong báo `toast`), `Esc` hoặc rời ô hủy và giữ giá trị cũ.
- Trong thân bảng, phím `↑` / `↓` di chuyển tiêu điểm sang cùng cột ở dòng kề (trừ khi đang sửa trong `Input`).

## Responsive

- Từ `lg` trở lên: trang chi tiết chia hai cột (nội dung tab 2 phần, tóm tắt 1 phần); dưới `lg` xếp một cột dọc.
- Tại 390px: toàn trang không cuộn ngang; `Table` tự cuộn ngang bên trong vùng chứa có thể nhận tiêu điểm bàn phím.

## Trạng thái

- Đủ 5 trạng thái (`ready`, `loading`, `empty`, `error`, `forbidden`) kèm trạng thái tìm không thấy ("Không có khách hàng phù hợp" + "Xóa tìm kiếm").
- Thanh công cụ và `h1` giữ nguyên ở mọi trạng thái; `loading` dùng `Skeleton` đúng khung bảng và gắn `aria-busy="true"`.

## A11y

- Mọi ô thân bảng dùng `<td>`; tên bảng là "Danh sách khách hàng"; nút tên khách hàng là `<button>` mở Sheet, liên kết chi tiết là `<a>`.
- Ô tìm kiếm và các trường trong Dialog luôn có `<label>` hiển thị; ô sửa số điện thoại có `aria-label`, `aria-invalid` và `aria-describedby`.
- `AlertDialog` xóa luôn đưa tiêu điểm ban đầu vào nút "Hủy"; đóng `Sheet` và thoát sửa tại chỗ trả tiêu điểm về đúng nút đã mở.

## Không nên

- Dùng `window.confirm` để xóa bản ghi hoặc xóa ngay không hỏi xác nhận.
- Chỉ hiển thị biểu tượng sửa khi hover hoặc bỏ `<label>` của ô tìm kiếm.
- Đổi trực tiếp mảng đầu vào khi sắp xếp hoặc chỉ báo trạng thái bằng chấm màu không có chữ.

## Quy tắc liên quan

- `DS-WS-02`, `DS-WS-04`, `DS-WS-05`, `DS-WS-06`, `DS-WS-11`, `DS-WS-12`, `DS-WS-13`, `DS-WS-16`, `DS-WS-17`
- `DS-CORE-10`, `DS-CORE-20`, `DS-CORE-21`, `DS-CORE-32`, `DS-CORE-33`, `DS-CORE-53`, `DS-CORE-60`, `DS-CORE-62`
