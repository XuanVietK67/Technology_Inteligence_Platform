# Sheet

## Khi nào dùng

- Hiển thị bảng chi tiết bản ghi, nhật ký hoạt động hoặc bộ lọc nâng cao trượt từ cạnh phải/trái mà vẫn giữ ngữ cảnh trang phía sau.
- Dùng thay `Dialog` khi nội dung dài, có nhiều mục cần cuộn dọc.

## Props

- `Sheet`, `SheetTrigger`, `SheetClose`, `SheetPortal`, `SheetOverlay`, `SheetHeader`, `SheetFooter`, `SheetTitle`, `SheetDescription`.
- `SheetContent`: `side?: 'right' | 'left'` (mặc định `'right'`), `showCloseButton?: boolean` (mặc định `true`), `closeLabel?: string` (mặc định theo locale đã cài).
- Chiều rộng mặc định `w-full max-w-md` (tràn đủ màn 390px và giới hạn gọn trên desktop).

## A11y

- Dựng trên Radix `Dialog`: khóa focus bên trong, đóng bằng phím `Esc` và trả focus về nút mở (`DS-CORE-32`).
- Luôn đi kèm `SheetTitle` và `SheetDescription` (hoặc đặt `aria-describedby={undefined}`).
- Nút đóng dùng `IconButton` với `aria-label` theo locale đã cài, hiển thị ở góc trên phải nhưng đứng cuối thứ tự Tab theo chủ ý để focus ban đầu rơi vào trường đầu tiên.

## Không nên

- Dùng `Sheet` cho xác nhận hành động xóa — hãy dùng `AlertDialog` (`DS-CORE-60`).
- Mở chồng nhiều `Sheet` cùng lúc che mất ngữ cảnh chính.
- Đặt quá nhiều nút `primary` trong chân ngăn (`DS-WS-02`).
