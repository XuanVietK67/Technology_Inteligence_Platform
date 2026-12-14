# Badge

## Khi nào dùng

- Hiển thị trạng thái bản ghi (đơn hàng, thanh toán, quy trình) hoặc phân loại ngắn trong bảng và tiêu đề (`DS-WS-06`).

## Props

- `variant`: `'neutral' | 'success' | 'warning' | 'danger' | 'info'` (mặc định `'neutral'`).
- `children`: `ReactNode` — luôn có nhãn chữ ngắn bằng tiếng Việt, có thể kèm biểu tượng `aria-hidden="true"`.

## A11y

- Không truyền đạt thông tin chỉ bằng màu sắc (`DS-CORE-35`); luôn hiển thị chữ rõ nghĩa.
- Mọi cặp màu chữ/nền dùng token `status-*` và `status-*-surface` đạt độ tương phản ≥ 4.5:1.

## Không nên

- Biến `Badge` thành nút bấm (nếu cần tương tác, hãy dùng `Button`).
- Hiển thị chấm màu đơn lẻ không kèm nhãn chữ.
