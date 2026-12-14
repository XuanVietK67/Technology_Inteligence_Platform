# Tabs

## Khi nào dùng

- Chia nội dung liên quan trong cùng một ngữ cảnh (ví dụ trang chi tiết khách hàng) thành các mục ngang hàng chuyển tại chỗ.
- Dùng `line` cho phân mục cấp trang/khối chính và `segmented` cho bộ chuyển gọn như khung thời gian.

## Props

- `Tabs`: `value`, `defaultValue`, `onValueChange`, `orientation`.
- `TabsList`: `variant?: 'line' | 'segmented'` (mặc định `'line'`).
- `TabsTrigger`: `value`, `disabled`, `variant?` (kế thừa từ `TabsList`).
- `TabsContent`: `value`, `forceMount?`.

## A11y

- Di chuyển giữa các tab bằng `ArrowLeft` / `ArrowRight`, `Home`, `End`; tab đang chọn có `aria-selected="true"`.
- Cả `TabsTrigger` và `TabsContent` (`tabIndex={0}`) đều tự mang `focus-visible:outline-2 outline-offset-2 outline-focus-ring`.
- `TabsList` cuộn ngang nội bộ (`overflow-x-auto`), `TabsTrigger` giữ một dòng (`whitespace-nowrap`) nên nhãn dài không bị cắt và không gây cuộn trang (`DS-CORE-52`).

## Không nên

- Dùng `Tabs` thay cho điều hướng đổi URL giữa các trang độc lập — hãy dùng thẻ `<a>`.
- Lồng nhiều tầng `Tabs` trong nhau gây rối phân cấp.
- Để nhãn tab cắt cụt bằng `truncate` khiến người dùng không đọc hết tên mục.
