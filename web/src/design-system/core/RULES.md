# Quy tắc chung (DS-CORE)

Mọi giao diện, component và pattern trong repo và các sản phẩm dùng design system này phải tuân thủ các quy tắc dưới đây. Mỗi quy tắc có mã cố định để review và tự động hóa kiểm tra.

## Token và component

- **DS-CORE-01** Chỉ dùng token trong contract (class Tailwind sinh từ token hoặc `var(--ds-…)`); không dùng mã màu literal (hex, `rgb()`/`rgba()`, `hsl()`/`hsla()`, `oklch()`, `oklab()`), không dùng class màu palette Tailwind (`bg-blue-500`, `text-white`…) ngoài `systems/*/tokens.css`; không dùng `dark:` cho màu và không dùng cỡ chữ, bo góc, đổ bóng ngoài contract (`text-5xl`, `rounded-2xl`). Kiểm bằng: check-ds, review.
- **DS-CORE-02** Không dùng giá trị arbitrary Tailwind (`p-[13px]`, `bg-[#fff]`, `w-[calc(…)]`); dùng thang có sẵn (`min-w-32`, `h-4.5`, `ring-3`, `z-100`) hoặc biến `(--ds-…)`, `(--radix-…)`. Arbitrary variant (`data-[state=open]:`, `[&>svg]:`) được phép. Kiểm bằng: check-ds.
- **DS-CORE-03** Mỗi `systems/*/tokens.css` phải định nghĩa mọi token contract trong `:root`; mọi token đánh dấu "theo theme" phải định nghĩa lại trong `.dark`. Kiểm bằng: check-ds.
- **DS-CORE-04** Mọi cặp tương phản trong contract phải đạt ngưỡng (4.5:1 cho chữ thường; 3:1 cho chữ lớn, viền điều khiển, focus ring) ở cả light và dark; màu trong cặp không được trong suốt. Kiểm bằng: check-ds.
- **DS-CORE-05** Dùng lại component có sẵn trong `core/ui` trước khi viết mới; component mới đưa vào `core/ui` phải kèm trang demo trên playground. Kiểm bằng: review.
- **DS-CORE-06** Trong product, không sửa file trong `src/design-system/`; cần đổi thì sửa ở repo design system rồi chạy lại `install-ds` (file đã sửa bị báo xung đột và không được cập nhật). Kiểm bằng: review.

## Trạng thái dữ liệu

- **DS-CORE-10** Mọi view tải dữ liệu phải có đủ 4 trạng thái: loading, empty, error và success. Kiểm bằng: review, e2e.
- **DS-CORE-11** Trạng thái loading dùng skeleton giữ đúng bố cục nội dung; không để màn trắng và không gây nhảy layout khi tải xong. Kiểm bằng: review.
- **DS-CORE-12** Trạng thái empty giải thích ngắn gọn vì sao trống và có một hành động chính rõ ràng (ví dụ: tạo mới hoặc xóa bộ lọc). Kiểm bằng: review.
- **DS-CORE-13** Trạng thái error giải thích bằng tiếng Việt việc gì bị lỗi, không lộ thông tin kỹ thuật; có nút "Thử lại" chạy lại đúng yêu cầu và giữ nguyên dữ liệu đã nhập. Kiểm bằng: review.
- **DS-CORE-14** Hành động bất đồng bộ: nút hiển thị trạng thái đang xử lý và chặn bấm lặp; kết quả thông báo bằng toast hoặc inline. Kiểm bằng: review.

## Form và validation

- **DS-CORE-20** Mọi trường nhập đều có `<label>` hiển thị gắn với input; không dùng placeholder thay cho label. Kiểm bằng: lint, e2e, review.
- **DS-CORE-21** Kiểm tra hợp lệ khi rời trường (`onBlur`) và khi submit, không báo lỗi theo từng phím gõ; lỗi hiển thị ngay dưới trường, input có `aria-invalid` và `aria-describedby` trỏ tới thông báo lỗi. Kiểm bằng: review.
- **DS-CORE-22** Khi submit có lỗi, tự động đưa focus về trường lỗi đầu tiên; form dài có khối tóm tắt lỗi ở đầu form. Kiểm bằng: review.
- **DS-CORE-23** Đánh dấu trường bắt buộc nhất quán; định dạng dữ liệu mong đợi được ghi sẵn dưới trường trước khi người dùng nhập. Kiểm bằng: review.

## Accessibility (WCAG 2.2 AA)

- **DS-CORE-30** Đạt 0 vi phạm axe-core (các tag `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`) trên mọi trang playground, ở cả light và dark. Kiểm bằng: e2e.
- **DS-CORE-31** Focus hiển thị rõ: `focus-visible:outline-2 outline-offset-2 outline-focus-ring` (outline ≥ 2px, màu đặc); không xóa outline nếu không có chỉ báo thay thế tương đương. Kiểm bằng: e2e, review.
- **DS-CORE-32** Sử dụng được hoàn toàn bằng bàn phím; thứ tự Tab khớp thứ tự thị giác; dialog giữ focus bên trong, phím Esc đóng dialog và trả focus về nút mở. Kiểm bằng: review.
- **DS-CORE-33** Dùng HTML đúng ngữ nghĩa: `button` cho hành động, `a` cho điều hướng; nút chỉ có icon phải có `aria-label`; ảnh có `alt`; mỗi trang có đúng một `h1`. Kiểm bằng: lint, e2e.
- **DS-CORE-34** Vùng bấm tối thiểu 24×24px (WCAG 2.5.8); chiều cao điều khiển lấy từ token density trong contract. Kiểm bằng: e2e.
- **DS-CORE-35** Tôn trọng `prefers-reduced-motion`; không truyền đạt thông tin chỉ bằng màu sắc mà phải kèm chữ hoặc icon. Kiểm bằng: review.

## Responsive

- **DS-CORE-40** Không xuất hiện cuộn ngang ở mức trang tại chiều rộng 390px; bảng rộng phải cuộn bên trong khung chứa của nó. Kiểm bằng: e2e.
- **DS-CORE-41** Bố cục hoạt động ổn định từ 390px đến 1440px; không có thông tin hoặc hành động chỉ hiện khi hover. Kiểm bằng: review.

## Nội dung và ngôn ngữ

- **DS-CORE-50** Toàn bộ chữ trên UI theo locale đã cài của product (`vi` hoặc `en`), viết hoa đầu câu (không dùng Title Case), thuật ngữ thống nhất; nút hành động bắt đầu bằng động từ (ví dụ: "Lưu thay đổi" / "Save changes"). Kiểm bằng: review.
- **DS-CORE-51** Khai báo `<html lang>` khớp với locale đã cài (`locale` từ `src/design-system/core/i18n/locale.ts`); font chữ phải đủ glyph cho locale đó (Inter hỗ trợ cả hai). Kiểm bằng: e2e, review.
- **DS-CORE-52** Chịu được nhãn dài (≥ 40 ký tự): không khóa cứng chiều rộng nút hay nhãn; cho chữ xuống dòng hoặc cắt gọn kèm cách xem đầy đủ. Kiểm bằng: review.
- **DS-CORE-53** Số, tiền tệ và ngày tháng định dạng bằng `Intl` theo locale đã cài (`vi-VN` hoặc `en-US`) qua `core/lib/format.ts`; riêng `formatVnd` luôn giữ `vi-VN`. Kiểm bằng: review.

## Hành động nguy hiểm

- **DS-CORE-60** Hành động xóa hoặc không thể hoàn tác phải xác nhận bằng dialog trong trang (AlertDialog), nêu rõ đối tượng và hậu quả; nút xác nhận dùng kiểu danger với nhãn cụ thể (ví dụ: "Xóa 3 đơn hàng"); không dùng `window.confirm`, `alert`, `prompt`. Kiểm bằng: review.
- **DS-CORE-61** Hành động có thể hoàn tác thì thực thi ngay kèm toast có nút "Hoàn tác", không mở dialog hỏi xác nhận. Kiểm bằng: review.
- **DS-CORE-62** Dialog xác nhận hành động nguy hiểm khi mở phải đặt focus ban đầu ở nút "Hủy". Kiểm bằng: review.
