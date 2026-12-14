# Pattern của hệ thống `workspace` (`patterns/`)

Thư mục này chứa 4 pattern theo đơn vị làm việc chính của ứng dụng quản trị nội bộ, xây dựng hoàn toàn từ `core/ui` và token trong `core/tokens/contract.md`.

## Danh sách pattern

| Thư mục | Đơn vị làm việc | Trang demo |
|---|---|---|
| `app-shell` | Khung ứng dụng chung (thanh bên, header, bảng lệnh) | `patterns/app-shell` |
| `record` | Khách hàng, công ty, hồ sơ | `patterns/record-list`, `patterns/record-detail` |
| `task` | Công việc, đầu việc theo trạng thái và người phụ trách | `patterns/task-list`, `patterns/task-detail` |
| `transaction` | Đơn hàng, giao dịch, hóa đơn kèm số liệu và biểu đồ | `patterns/transaction-overview`, `patterns/transaction-detail` |

## Quy ước tổ chức file

1. **Tách component trình bày và file demo:**
   - File pattern (`record-list.tsx`, `task-list.tsx`, …) là component trình bày thuần: nhận dữ liệu, `status` (kiểu `ViewStatus` từ `status.ts`), callback hành động và hàm tạo `href` qua props; tự giữ state giao diện cục bộ (sắp xếp, chọn, sửa tại chỗ, chế độ xem). Không đọc URL, không phụ thuộc playground.
   - File `*.demo.tsx` bọc pattern trong `DemoShell` (từ `app-shell/demo-shell.tsx`), cung cấp dữ liệu mẫu tiếng Việt cố định trong `demo-data.ts` và nối điều hướng playground.
   - Hàm tiện ích và hằng không phải component đặt trong file `.ts` riêng (`record-utils.ts`, `task-utils.ts`); dữ liệu mẫu chỉ dùng cho demo đặt trong `demo-data.ts`.
   - **Quy ước tên file demo:** mọi file có từ `demo` tách bởi đầu/cuối tên, `.` hoặc `-` (regex `/(^|[.-])demo([.-]|$)/`, ví dụ `demo.ts`, `demo-shell.tsx`, `demo-data.ts`, `*.demo.tsx`) là file demo và bị `scripts/install-ds.mjs` bỏ qua khi cài vào product. File không-demo không được import file demo.
   - **Cô lập giữa các pattern:** file không-demo không được import file thuộc thư mục pattern khác (chỉ file demo được phép import `app-shell/demo-shell`). File pattern tương tác đặt `'use client'` ở dòng đầu file.
2. **Helper demo dùng chung (`demo.ts`) và kiểu trạng thái (`status.ts`):**
   - `status.ts` định nghĩa `ViewStatus` dùng chung cho các pattern (được cài sang product); `demo.ts` chỉ dùng cho file `*.demo.tsx` và `DemoShell`.
   - `demoStatus()` đọc `?state=loading|empty|error|forbidden` (giá trị lạ về `ready`); nút "Thử lại" chuyển `loading` trong 600ms rồi về `ready`.
   - `demoHref(page)` tạo liên kết `?system=workspace&theme=...&density=...&page=<page>` giữ nguyên chế độ sáng/tối và mật độ hiện tại.
3. **Thư viện biểu đồ:**
   - Chỉ thư mục `transaction/` (cụ thể `revenue-chart.tsx`) được phép import Recharts; `core/ui` và các pattern khác không phụ thuộc Recharts.
4. **Quy ước demo cho Playground và e2e:**
   - Mọi file `patterns/**/<stem>.demo.tsx` export `title` (chuỗi tiếng Việt) và `default` component để Playground nạp toàn màn hình tại `?page=patterns/<stem>`.
