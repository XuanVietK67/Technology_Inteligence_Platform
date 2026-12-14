# Tooltip

## Khi nào dùng

- Giải thích ngắn cho nút chỉ có icon (`IconButton`, `DS-WS-08`) hoặc bổ sung gợi ý phím tắt (`DS-WS-07`).
- Chỉ chứa thông tin bổ trợ ngắn gọn, không chứa nút bấm hay liên kết bên trong.

## Props

- `Tooltip`: bọc sẵn `TooltipProvider` với `delayDuration` mặc định `300` (ms), cùng toàn bộ props của Radix `Tooltip.Root`.
- `TooltipTrigger`: nên dùng `asChild` bọc phần tử nhận được focus như `IconButton` hoặc `Button`.
- `TooltipContent`: `side`, `sideOffset` (mặc định `6`), `shortcut?: string` (hiển thị phím tắt kèm theo).
- `TooltipProvider`: dùng khi muốn dùng chung thời gian trễ cho một nhóm nhiều tooltip.

## A11y

- Khi di chuyển tới phần tử kích hoạt bằng phím `Tab` (hoặc gọi `.focus()`), tooltip mở ngay lập tức không chờ delay và gắn `role="tooltip"` cùng `aria-describedby`.
- Dùng cặp màu `surface-inverse` / `text-inverse` đạt tương phản ≥ 4.5:1 ở cả light và dark.
- Đóng bằng phím `Esc` hoặc khi rời focus.

## Không nên

- Giấu thông tin thiết yếu hoặc hướng dẫn bắt buộc chỉ trong tooltip (`DS-CORE-41`).
- Đặt nội dung tương tác (nút, link) bên trong `TooltipContent` — hãy dùng `Dialog` hoặc `DropdownMenu`.
- Gắn `TooltipTrigger` trực tiếp lên phần tử không focus được như `<span>` hay `<div>`.
