# Field

## Khi nào dùng

- Bọc mọi điều khiển nhập liệu (`Input`, `Textarea`, `Select`, `Combobox`) để gắn nhãn hiển thị, dòng gợi ý định dạng và thông báo lỗi nhất quán theo `DS-CORE-20..23`.

## Props

- `label`: `string` — nhãn hiển thị của trường.
- `hint?`: `string` — mô tả định dạng mong đợi, hiện dưới điều khiển.
- `error?`: `string` — thông báo lỗi tiếng Việt (kèm icon, màu `status-danger`).
- `required?`: `boolean` — thêm dấu `*` (`aria-hidden`) sau nhãn và truyền `required` vào điều khiển.
- `id?`: `string` — `id` tùy chọn; mặc định sinh bằng `useId()`.
- `children`: `(props: FieldControlProps) => ReactNode` — nhận `{ id, required?, 'aria-invalid'?, 'aria-describedby'? }`.

## A11y

- Tự nối `<label htmlFor>` với `id` của điều khiển.
- Khi có `hint` và/hoặc `error`, `aria-describedby` nối đầy đủ `id` tương ứng; khi có `error`, truyền `aria-invalid="true"`.

## Không nên

- Dùng `placeholder` thay cho `Field` / `<label>` hiển thị.
- Bỏ qua việc spread `props` từ render prop vào điều khiển con.
