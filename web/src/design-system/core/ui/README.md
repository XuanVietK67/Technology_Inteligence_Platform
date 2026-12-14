# Thư mục component dùng chung (`core/ui`)

Thư mục này chứa bộ component UI dùng chung cho mọi design system trong repo, dựng theo công thức shadcn/ui trên nền `radix-ui` và chỉ dùng semantic token.

## Nguyên tắc

- Chỉ dùng các token ngữ nghĩa đã khai báo trong `core/tokens/contract.md` (qua class Tailwind sinh từ `core/tokens/theme.css` hoặc `var(--ds-…)`).
- Tuân thủ đầy đủ quy tắc trong `core/RULES.md` (không mã màu literal, không giá trị arbitrary Tailwind, đạt WCAG 2.2 AA).
- Không chứa màu thương hiệu hay phong cách riêng của từng system; mọi khác biệt giao diện đi qua `systems/<id>/tokens.css`.
- Gộp class bằng `cn` từ `@core/lib/utils` (đã cấu hình `extendTailwindMerge` cho `text-table` và các spacing token mật độ).
- Mọi trường nhập liệu trong form và demo bọc bằng `Field` (`@core/ui/field/field`) để tự nối `<label htmlFor>`, `required`, `aria-invalid` và `aria-describedby`.
- Các export không phải component (biến thể `cva`, hook, hàm tiện ích) đặt trong file `.ts` riêng để thỏa `react-refresh/only-export-components`.
- **Tương thích Server Components (`'use client'`):** đặt `'use client'` ở dòng đầu file `.ts`/`.tsx` không-demo, không-test khi file gọi React hook, dùng `createContext`, import `radix-ui`/`sonner`/`cmdk`/`recharts`, có handler JSX nội tuyến, hoặc re-export từ file client. Các file chỉ định nghĩa biến thể `cva`/kiểu hoặc component trình bày thuần (ví dụ `tabs-variants.ts`, `button-variants.ts`) không đặt directive để Server Component gọi trực tiếp.
- **Toast phía client:** `core/ui/toast/toast.ts` import `sonner` nên có `'use client'`; chỉ gọi `toast()` trong Client Component hoặc event handler phía trình duyệt (không gọi ở Server Component; `<Toaster />` có thể đặt trong layout).

## Quy ước thư mục và trang demo

Mỗi component nằm trong thư mục riêng `core/ui/<tên>/`:

- `<tên>.tsx`: mã nguồn component (kèm file `.ts` phụ nếu có biến thể hoặc hàm tiện ích).
- `<tên>.demo.tsx`: trang mẫu cho Playground (tự nạp tại `?page=ui/<tên>`), export `title` tiếng Việt và component mặc định.
- `README.md`: tài liệu ngắn ≤ 60 dòng với đủ 4 mục `## Khi nào dùng`, `## Props`, `## A11y`, `## Không nên`.

```tsx
export const title = 'Tên component bằng tiếng Việt';

export default function ComponentDemo() {
  return <div>...</div>;
}
```

## Danh sách component

| Nhóm | Component |
|---|---|
| Hành động | `button`, `icon-button` |
| Biểu mẫu | `field`, `input`, `textarea`, `checkbox`, `radio`, `switch`, `select`, `combobox` |
| Hiển thị & trạng thái | `badge`, `avatar`, `skeleton`, `empty-state`, `table`, `pagination` |
| Điều hướng & lớp nổi | `tabs`, `tooltip`, `dropdown-menu`, `dialog` (kèm `alert-dialog`), `sheet`, `toast`, `command` |
