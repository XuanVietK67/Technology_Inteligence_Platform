const viCollator = new Intl.Collator('vi', { numeric: true, sensitivity: 'base' });

/** So sánh hai chuỗi tiếng Việt theo bảng chữ cái và giá trị số. */
export function compareVi(a: string, b: string): number {
  return viCollator.compare(a, b);
}

export function normalizeVi(value: string): string {
  return value
    .toLowerCase()
    .replace(/đ/g, 'd')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .trim()
    .replace(/\s+/g, ' ');
}

export function viFilter(value: string, search: string, keywords?: string[]): number {
  const query = normalizeVi(search);
  if (!query) return 1;
  const text = keywords?.length ? `${value} ${keywords.join(' ')}` : value;
  return normalizeVi(text).includes(query) ? 1 : 0;
}

export function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return '';
  if (parts.length === 1) {
    return (parts[0]?.charAt(0) ?? '').toLocaleUpperCase('vi-VN');
  }
  const first = parts[0]?.charAt(0) ?? '';
  const last = parts[parts.length - 1]?.charAt(0) ?? '';
  return `${first}${last}`.toLocaleUpperCase('vi-VN');
}
