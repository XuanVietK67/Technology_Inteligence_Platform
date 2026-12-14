# Switch

## Khi nào dùng

- Bật hoặc tắt một thiết lập có hiệu lực ngay lập tức mà không cần nhấn nút xác nhận.

## Props

- `size`: `'sm' | 'md'` (mặc định `'md'`).
- Kế thừa `Switch.Root` của Radix UI (`checked`, `defaultChecked`, `onCheckedChange`, `disabled`, `id`).

## A11y

- Vùng bấm cả hai cỡ đều cao tối thiểu 24px (`h-6`), đạt `DS-CORE-34`.
- Hỗ trợ bật/tắt bằng phím `Space`, vòng focus rõ bằng `focus-visible:outline-2 outline-offset-2 outline-focus-ring`.
- Luôn gắn `<label htmlFor>` hoặc `aria-label` mô tả rõ cài đặt đang điều khiển.

## Không nên

- Dùng `Switch` trong biểu mẫu chỉ áp dụng sau khi bấm "Lưu" (hãy dùng `Checkbox`).
- Đặt nhãn phủ định gây nhầm lẫn (ví dụ: "Không gửi email").
