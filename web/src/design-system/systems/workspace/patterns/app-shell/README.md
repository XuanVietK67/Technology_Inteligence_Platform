# App shell (`app-shell`)

## Khi nào dùng

- Dùng làm khung ứng dụng thống nhất cho mọi màn hình trong hệ thống `workspace` (danh sách, chi tiết, tổng quan).
- Dùng khi ứng dụng có từ 3 phân hệ trở lên cần điều hướng cố định, đường dẫn breadcrumb và bảng lệnh nhanh.

## Cấu thành

- Thanh bên (`aside` + `<nav aria-label="Điều hướng chính">`) gồm tên sản phẩm, danh sách liên kết và nút thu gọn/mở rộng.
- Header cố định (`<header>`) gồm nút mở menu di động, breadcrumb (`<nav aria-label="Đường dẫn">`), nút mở bảng lệnh và menu tài khoản (`Avatar` + `DropdownMenu`, chỉ hiện khi truyền prop `user`; prop `user` là tùy chọn, bỏ qua khi sản phẩm không có đăng nhập).
- Bảng lệnh (`CommandDialog`) hỗ trợ lọc tiếng Việt không dấu (`viFilter`), nhóm "Điều hướng" và nhóm "Tạo mới".
- Vùng nội dung chính (`<main>`) có thanh công cụ tùy chọn (`h1` + tối đa một nút `primary`) và nội dung trang.

## Hành vi

- Bấm "Thu gọn thanh bên" (`aria-expanded="true"`) thu gọn còn cột biểu tượng; liên kết giữ chữ `sr-only` kèm `Tooltip`, trạng thái không lưu vào trình duyệt.
- Nhấn `Ctrl+K` / `⌘+K` ở bất kỳ đâu trong khung hoặc bấm "Tìm kiếm hoặc chạy lệnh" để mở `CommandDialog`; nhấn `Esc` đóng và trả tiêu điểm về phần tử trước đó.
- Trang chảy theo cuộn của tài liệu (`document`); thanh bên và header dùng `sticky` thay vì khóa `h-dvh overflow-hidden`.

## Responsive

- Từ `md` trở lên: hiện thanh bên thu gọn được; nút bảng lệnh hiện chữ và phím tắt; ẩn nút mở menu di động.
- Dưới `md` (390px): ẩn thanh bên; hiện `IconButton` "Mở menu điều hướng" mở `Sheet` bên trái tiêu đề "Điều hướng"; nút bảng lệnh rút gọn thành `IconButton`.

## Trạng thái

- Trạng thái liên kết hiện tại đánh dấu bằng `aria-current="page"` và nền `bg-surface-selected`.
- Thanh bên có hai trạng thái hiển thị: mở rộng (`w-sidebar`) và thu gọn (`w-14`).
- Bảng lệnh có trạng thái rỗng theo locale đã cài khi từ khóa không khớp lệnh nào.

## A11y

- Landmark rõ ràng: `<header>`, `<nav aria-label="Điều hướng chính">`, `<nav aria-label="Đường dẫn">`, `<main>`.
- Dưới `md` thanh bên bị ẩn (`display: none`) và `Sheet` chỉ render khi mở nên không bao giờ trùng landmark điều hướng.
- Mọi nút chỉ có biểu tượng đều dùng `IconButton` có `aria-label` kèm `Tooltip`; phím tắt chỉ báo bằng `aria-keyshortcuts="Control+K Meta+K"`.
- Đóng `CommandDialog` và `Sheet` bằng `Esc` luôn trả tiêu điểm về nút hoặc phần tử đã kích hoạt trước đó.

## Không nên

- Khóa chiều cao bằng `h-dvh overflow-hidden` làm cắt ảnh chụp toàn trang và hỏng cuộn tự nhiên trên di động.
- Đặt hai nút biến thể `primary` trong cùng thanh công cụ của khung ứng dụng.
- Dùng logo ảnh độc quyền hoặc ẩn nhãn truy cập của liên kết khi thu gọn thanh bên.

## Quy tắc liên quan

- `DS-WS-02`, `DS-WS-03`, `DS-WS-07`, `DS-WS-08`, `DS-WS-09`, `DS-WS-10`
- `DS-CORE-30`, `DS-CORE-31`, `DS-CORE-32`, `DS-CORE-33`, `DS-CORE-40`
