# Command

## Khi nào dùng

- Cho phép tìm kiếm và thực thi nhanh các hành động hoặc điều hướng bằng bàn phím (`Ctrl/⌘+K`, `DS-WS-07`).
- Làm lõi tìm kiếm và danh sách lựa chọn cho `Combobox`.

## Props

- `Command`: nhận props của `cmdk`, mặc định `filter={viFilter}` (lọc tiếng Việt không dấu) và `label` theo locale đã cài.
- `CommandDialog`: nhận props của `Dialog`, thêm `title?: string` và `description?: string` (mặc định theo locale đã cài), `showCloseButton?: boolean`.
- `CommandInput`, `CommandList`, `CommandEmpty`, `CommandGroup`, `CommandItem`, `CommandSeparator`, `CommandShortcut`.

## A11y

- `CommandDialog` luôn gắn `DialogTitle` và `DialogDescription` dạng `sr-only`, khóa focus trong hộp thoại và đóng bằng `Esc`.
- Ô nhập `CommandInput` tự mang vòng focus `focus-visible:outline-2 outline-offset-2 outline-focus-ring` và liên kết nhãn `cmdk-label`.
- `CommandList` giới hạn chiều cao `max-h-72` và cuộn bên trong, tránh tràn khung.

## Không nên

- Thay bộ lọc `viFilter` bằng tìm kiếm phân biệt dấu tiếng Việt (khiến gõ "tao don" không ra "Tạo đơn hàng").
- Bỏ `CommandEmpty` khiến người dùng thấy khung trắng khi không có kết quả khớp.
- Nhồi hàng trăm mục không phân nhóm vào cùng một danh sách phẳng.
