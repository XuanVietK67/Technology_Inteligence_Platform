import { compareVi } from '../../../../core/lib/vi';

export type CustomerStatus = 'active' | 'onboarding' | 'at_risk' | 'inactive';

export interface Customer {
  id: string;
  name: string;
  contact: string;
  email: string;
  phone: string;
  status: CustomerStatus;
  owner: string;
  revenue: number;
  createdAt: string;
  industry: string;
  taxCode: string;
  address: string;
  note?: string;
}

export interface CustomerOrder {
  id: string;
  date: string;
  status: 'completed' | 'processing' | 'pending';
  amount: number;
}

export interface CustomerActivity {
  id: string;
  timestamp: string;
  actor: string;
  summary: string;
}

export type CustomerSortKey = 'name' | 'revenue' | 'createdAt';
export type SortDirection = 'asc' | 'desc';

export const CUSTOMER_STATUS_LABEL: Record<CustomerStatus, string> = {
  active: 'Đang hợp tác',
  onboarding: 'Đang triển khai',
  at_risk: 'Cần chú ý',
  inactive: 'Tạm dừng',
};

export const CUSTOMER_STATUS_VARIANT: Record<
  CustomerStatus,
  'success' | 'info' | 'warning' | 'neutral'
> = {
  active: 'success',
  onboarding: 'info',
  at_risk: 'warning',
  inactive: 'neutral',
};

export const ORDER_STATUS_LABEL: Record<CustomerOrder['status'], string> = {
  completed: 'Hoàn tất',
  processing: 'Đang xử lý',
  pending: 'Chờ thanh toán',
};

export const ORDER_STATUS_VARIANT: Record<
  CustomerOrder['status'],
  'success' | 'info' | 'warning'
> = {
  completed: 'success',
  processing: 'info',
  pending: 'warning',
};

const PHONE_RE = /^0\d{9}$/;

/** Kiểm tra số điện thoại Việt Nam gồm đúng 10 chữ số bắt đầu bằng 0 (bỏ qua khoảng trắng). */
export function isValidPhone(value: string): boolean {
  return PHONE_RE.test(value.replace(/\s+/g, ''));
}

/** Sắp xếp danh sách khách hàng theo tên (compareVi), doanh thu hoặc ngày tạo; trả về mảng mới. */
export function sortCustomers(
  rows: readonly Customer[],
  key: CustomerSortKey,
  dir: SortDirection,
): Customer[] {
  const factor = dir === 'asc' ? 1 : -1;
  return [...rows].sort((a, b) => {
    let diff = 0;
    if (key === 'name') {
      diff = compareVi(a.name, b.name);
    } else if (key === 'revenue') {
      diff = a.revenue - b.revenue;
    } else {
      diff = a.createdAt.localeCompare(b.createdAt);
    }
    return diff * factor;
  });
}
