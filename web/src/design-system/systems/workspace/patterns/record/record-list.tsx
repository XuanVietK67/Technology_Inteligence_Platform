'use client';

import {
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
} from 'react';
import {
  AlertCircle,
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  ExternalLink,
  Pencil,
  Plus,
  Search,
  ShieldAlert,
  Trash2,
  Users,
} from 'lucide-react';
import { formatDate, formatVnd } from '../../../../core/lib/format';
import { cn } from '../../../../core/lib/utils';
import { normalizeVi } from '../../../../core/lib/vi';
import { Avatar } from '../../../../core/ui/avatar/avatar';
import { Badge } from '../../../../core/ui/badge/badge';
import { Button } from '../../../../core/ui/button/button';
import { Checkbox } from '../../../../core/ui/checkbox/checkbox';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '../../../../core/ui/dialog/alert-dialog';
import { EmptyState } from '../../../../core/ui/empty-state/empty-state';
import { Input } from '../../../../core/ui/input/input';
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from '../../../../core/ui/sheet/sheet';
import { Skeleton } from '../../../../core/ui/skeleton/skeleton';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '../../../../core/ui/table/table';
import { toast } from '../../../../core/ui/toast/toast';
import type { ViewStatus } from '../status';
import {
  CUSTOMER_STATUS_LABEL,
  CUSTOMER_STATUS_VARIANT,
  isValidPhone,
  sortCustomers,
  type Customer,
  type CustomerSortKey,
  type SortDirection,
} from './record-utils';

export interface RecordListProps {
  customers: Customer[];
  status: ViewStatus;
  detailHref: (customerId: string) => string;
  overviewHref: string;
  onRetry?: () => void;
  onCreate?: () => void;
  onDeleteCustomers?: (ids: string[]) => void;
  onUpdatePhone?: (customerId: string, phone: string) => void;
}

interface SortState {
  key: CustomerSortKey;
  dir: SortDirection;
}

const SKELETON_ROWS = [1, 2, 3, 4, 5, 6];

export function RecordList({
  customers,
  status,
  detailHref,
  overviewHref,
  onRetry,
  onCreate,
  onDeleteCustomers,
  onUpdatePhone,
}: RecordListProps) {
  const searchId = useId();
  const phoneErrorId = useId();

  const [query, setQuery] = useState('');
  const [sort, setSort] = useState<SortState | null>(null);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(() => new Set());
  const [quickViewId, setQuickViewId] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [phoneDraft, setPhoneDraft] = useState('');
  const [phoneError, setPhoneError] = useState<string | null>(null);

  const sheetReturnFocusRef = useRef<HTMLElement | null>(null);
  const searchInputRef = useRef<HTMLInputElement | null>(null);
  const pendingSearchFocusRef = useRef(false);
  const phoneInputRef = useRef<HTMLInputElement | null>(null);
  const phoneButtonRefs = useRef<Map<string, HTMLButtonElement>>(new Map());
  const pendingPhoneFocusRef = useRef<string | null>(null);
  const cancelDeleteRef = useRef<HTMLButtonElement | null>(null);

  const customerIdSet = useMemo(() => new Set(customers.map((c) => c.id)), [customers]);
  const activeSelectedIds = useMemo(() => {
    const next = new Set<string>();
    for (const id of selectedIds) {
      if (customerIdSet.has(id)) next.add(id);
    }
    return next;
  }, [selectedIds, customerIdSet]);

  const visibleRows = useMemo(() => {
    const normalized = normalizeVi(query);
    const filtered = normalized
      ? customers.filter((customer) => normalizeVi(customer.name).includes(normalized))
      : customers;
    return sort ? sortCustomers(filtered, sort.key, sort.dir) : filtered;
  }, [customers, query, sort]);

  const quickViewCustomer = useMemo(
    () => (quickViewId ? customers.find((c) => c.id === quickViewId) ?? null : null),
    [customers, quickViewId],
  );

  useEffect(() => {
    if (editingId && phoneInputRef.current) {
      phoneInputRef.current.focus();
      phoneInputRef.current.select();
      return;
    }
    if (!editingId && pendingPhoneFocusRef.current) {
      const targetId = pendingPhoneFocusRef.current;
      pendingPhoneFocusRef.current = null;
      phoneButtonRefs.current.get(targetId)?.focus();
    }
  }, [editingId]);

  useEffect(() => {
    if (!pendingSearchFocusRef.current) return;
    pendingSearchFocusRef.current = false;
    searchInputRef.current?.focus();
  }, [activeSelectedIds.size, customers.length]);

  function toggleSort(key: CustomerSortKey) {
    setSort((prev) => {
      if (!prev || prev.key !== key) return { key, dir: 'asc' };
      return { key, dir: prev.dir === 'asc' ? 'desc' : 'asc' };
    });
  }

  function ariaSortFor(key: CustomerSortKey): 'ascending' | 'descending' | 'none' {
    if (!sort || sort.key !== key) return 'none';
    return sort.dir === 'asc' ? 'ascending' : 'descending';
  }

  function sortIconFor(key: CustomerSortKey) {
    if (!sort || sort.key !== key) {
      return <ArrowUpDown aria-hidden="true" className="size-3.5 text-text-muted" />;
    }
    return sort.dir === 'asc' ? (
      <ArrowUp aria-hidden="true" className="size-3.5 text-text" />
    ) : (
      <ArrowDown aria-hidden="true" className="size-3.5 text-text" />
    );
  }

  const allVisibleSelected =
    visibleRows.length > 0 && visibleRows.every((row) => activeSelectedIds.has(row.id));
  const someVisibleSelected =
    !allVisibleSelected && visibleRows.some((row) => activeSelectedIds.has(row.id));

  function toggleAllVisible(checked: boolean | 'indeterminate') {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (checked === true) {
        for (const row of visibleRows) next.add(row.id);
      } else {
        for (const row of visibleRows) next.delete(row.id);
      }
      return next;
    });
  }

  function toggleRow(id: string, checked: boolean | 'indeterminate') {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (checked === true) next.add(id);
      else next.delete(id);
      return next;
    });
  }

  function confirmBulkDelete() {
    const ids = Array.from(activeSelectedIds);
    if (ids.length === 0) return;
    pendingSearchFocusRef.current = true;
    onDeleteCustomers?.(ids);
    setSelectedIds(new Set());
    if (quickViewId && ids.includes(quickViewId)) {
      setQuickViewId(null);
    }
    toast.success(`Đã xóa ${ids.length} khách hàng`);
  }

  function startPhoneEdit(customer: Customer) {
    setEditingId(customer.id);
    setPhoneDraft(customer.phone);
    setPhoneError(null);
  }

  function cancelPhoneEdit(restoreFocus: boolean) {
    const currentId = editingId;
    if (restoreFocus && currentId) {
      pendingPhoneFocusRef.current = currentId;
    }
    setEditingId(null);
    setPhoneDraft('');
    setPhoneError(null);
  }

  function commitPhoneEdit(customer: Customer) {
    const trimmed = phoneDraft.trim();
    if (!isValidPhone(trimmed)) {
      setPhoneError('Số điện thoại cần 10 chữ số');
      return;
    }
    onUpdatePhone?.(customer.id, trimmed);
    pendingPhoneFocusRef.current = customer.id;
    setEditingId(null);
    setPhoneDraft('');
    setPhoneError(null);
    toast.success('Đã cập nhật số điện thoại');
  }

  function handleBodyKeyDown(event: KeyboardEvent<HTMLTableSectionElement>) {
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    const target = event.target;
    if (!(target instanceof HTMLElement)) return;
    if (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA') return;

    const cell = target.closest('td');
    const row = cell?.closest('tr');
    const tbody = row?.closest('tbody');
    if (!cell || !row || !tbody) return;

    const colIndex = Array.from(row.children).indexOf(cell);
    if (colIndex < 0) return;

    const bodyRows = Array.from(tbody.querySelectorAll('tr'));
    const rowIndex = bodyRows.indexOf(row);
    const nextIndex = event.key === 'ArrowDown' ? rowIndex + 1 : rowIndex - 1;
    if (nextIndex < 0 || nextIndex >= bodyRows.length) return;

    const nextCell = bodyRows[nextIndex]?.children[colIndex];
    if (!(nextCell instanceof HTMLElement)) return;

    const focusable = nextCell.querySelector<HTMLElement>(
      'button:not([disabled]), a[href], input:not([disabled]), [tabindex]:not([tabindex="-1"])',
    );
    if (focusable) {
      event.preventDefault();
      focusable.focus();
    }
  }

  const selectedCount = activeSelectedIds.size;

  return (
    <div className="space-y-4">
      {status === 'loading' && (
        <div
          aria-busy="true"
          className="space-y-3"
        >
          <span className="sr-only">Đang tải danh sách khách hàng</span>
          <div className="flex items-end gap-3">
            <div className="w-full max-w-xs space-y-1.5">
              <Skeleton className="h-4 w-28" />
              <Skeleton className="h-control-md w-full" />
            </div>
          </div>
          <div className="overflow-hidden rounded-md border border-border bg-surface-raised">
            <div className="flex items-center gap-4 border-b border-border bg-surface-muted px-3 py-2.5">
              <Skeleton className="size-4" />
              <Skeleton className="h-3.5 w-32" />
              <Skeleton className="hidden h-3.5 w-24 sm:block" />
              <Skeleton className="hidden h-3.5 w-20 md:block" />
              <Skeleton className="ml-auto h-3.5 w-24" />
            </div>
            <div className="divide-y divide-border">
              {SKELETON_ROWS.map((idx) => (
                <div key={idx} className="flex h-row items-center gap-4 px-3">
                  <Skeleton className="size-4" />
                  <Skeleton className="h-4 w-44" />
                  <Skeleton className="hidden h-4 w-28 sm:block" />
                  <Skeleton className="hidden h-5 w-24 md:block" />
                  <Skeleton className="ml-auto h-4 w-24" />
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {(status === 'empty' || (status === 'ready' && customers.length === 0)) && (
        <EmptyState
          icon={<Users aria-hidden="true" />}
          title="Chưa có khách hàng"
          description="Danh sách khách hàng doanh nghiệp hiện đang trống. Hãy tạo hồ sơ đầu tiên để bắt đầu theo dõi."
          action={
            <Button variant="secondary" onClick={onCreate}>
              <Plus aria-hidden="true" className="size-4" />
              Tạo khách hàng
            </Button>
          }
        />
      )}

      {status === 'error' && (
        <EmptyState
          icon={<AlertCircle aria-hidden="true" />}
          title="Không tải được danh sách khách hàng."
          description="Kết nối dữ liệu tạm thời bị gián đoạn. Hãy thử tải lại danh sách."
          action={
            <Button variant="secondary" onClick={onRetry}>
              Thử lại
            </Button>
          }
        />
      )}

      {status === 'forbidden' && (
        <EmptyState
          icon={<ShieldAlert aria-hidden="true" />}
          title="Bạn không có quyền xem khách hàng"
          description="Liên hệ quản trị viên để được cấp quyền."
          action={
            <Button variant="outline" asChild>
              <a href={overviewHref}>Về tổng quan</a>
            </Button>
          }
        />
      )}

      {status === 'ready' && customers.length > 0 && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div className="w-full max-w-xs space-y-1.5">
              <label htmlFor={searchId} className="block text-sm font-medium text-text">
                Tìm khách hàng
              </label>
              <div className="relative">
                <Search
                  aria-hidden="true"
                  className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-text-muted"
                />
                <Input
                  ref={searchInputRef}
                  id={searchId}
                  type="search"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Nhập tên doanh nghiệp…"
                  className="pl-8"
                />
              </div>
            </div>

            {selectedCount > 0 && (
              <div
                role="region"
                aria-label="Hành động hàng loạt"
                className="flex flex-wrap items-center gap-2 rounded-md border border-border bg-surface-selected px-3 py-1.5"
              >
                <span className="text-sm font-medium text-text">
                  Đã chọn {selectedCount} khách hàng
                </span>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setSelectedIds(new Set())}
                >
                  Bỏ chọn
                </Button>
                <AlertDialog>
                  <AlertDialogTrigger asChild>
                    <Button size="sm" variant="danger">
                      <Trash2 aria-hidden="true" className="size-4" />
                      Xóa {selectedCount} khách hàng
                    </Button>
                  </AlertDialogTrigger>
                  <AlertDialogContent
                    onOpenAutoFocus={(event) => {
                      event.preventDefault();
                      cancelDeleteRef.current?.focus();
                    }}
                    onCloseAutoFocus={(event) => {
                      if (pendingSearchFocusRef.current) {
                        event.preventDefault();
                        pendingSearchFocusRef.current = false;
                        searchInputRef.current?.focus();
                      }
                    }}
                  >
                    <AlertDialogHeader>
                      <AlertDialogTitle>Xóa {selectedCount} khách hàng?</AlertDialogTitle>
                      <AlertDialogDescription>
                        Hành động này không thể hoàn tác. Hồ sơ và thông tin liên hệ của{' '}
                        {selectedCount} khách hàng đã chọn sẽ bị xóa khỏi danh sách.
                      </AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                      <AlertDialogCancel ref={cancelDeleteRef}>Hủy</AlertDialogCancel>
                      <AlertDialogAction variant="danger" onClick={confirmBulkDelete}>
                        Xóa {selectedCount} khách hàng
                      </AlertDialogAction>
                    </AlertDialogFooter>
                  </AlertDialogContent>
                </AlertDialog>
              </div>
            )}
          </div>

          {visibleRows.length === 0 ? (
            <EmptyState
              icon={<Search aria-hidden="true" />}
              title="Không có khách hàng phù hợp"
              description="Không tìm thấy doanh nghiệp nào khớp từ khóa đã nhập."
              action={
                <Button variant="secondary" onClick={() => setQuery('')}>
                  Xóa tìm kiếm
                </Button>
              }
            />
          ) : (
            <Table label="Danh sách khách hàng" aria-label="Danh sách khách hàng">
              <TableHeader>
                <TableRow>
                  <TableHead className="w-10">
                    <Checkbox
                      aria-label="Chọn tất cả khách hàng"
                      checked={
                        allVisibleSelected
                          ? true
                          : someVisibleSelected
                            ? 'indeterminate'
                            : false
                      }
                      onCheckedChange={toggleAllVisible}
                    />
                  </TableHead>
                  <TableHead aria-sort={ariaSortFor('name')} className="min-w-52">
                    <button
                      type="button"
                      onClick={() => toggleSort('name')}
                      className="inline-flex min-h-control-sm cursor-pointer items-center gap-1 rounded-sm text-xs font-medium text-text-muted transition-colors duration-(--ds-duration-fast) ease-standard hover:text-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring"
                    >
                      <span>Khách hàng</span>
                      {sortIconFor('name')}
                    </button>
                  </TableHead>
                  <TableHead className="min-w-36">Người liên hệ</TableHead>
                  <TableHead className="min-w-32">Trạng thái</TableHead>
                  <TableHead className="min-w-36">Người phụ trách</TableHead>
                  <TableHead className="min-w-44">Số điện thoại</TableHead>
                  <TableHead numeric aria-sort={ariaSortFor('revenue')} className="min-w-32">
                    <button
                      type="button"
                      onClick={() => toggleSort('revenue')}
                      className="ml-auto inline-flex min-h-control-sm cursor-pointer items-center gap-1 rounded-sm text-xs font-medium text-text-muted transition-colors duration-(--ds-duration-fast) ease-standard hover:text-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring"
                    >
                      <span>Doanh thu</span>
                      {sortIconFor('revenue')}
                    </button>
                  </TableHead>
                  <TableHead aria-sort={ariaSortFor('createdAt')} className="min-w-28">
                    <button
                      type="button"
                      onClick={() => toggleSort('createdAt')}
                      className="inline-flex min-h-control-sm cursor-pointer items-center gap-1 rounded-sm text-xs font-medium text-text-muted transition-colors duration-(--ds-duration-fast) ease-standard hover:text-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring"
                    >
                      <span>Ngày tạo</span>
                      {sortIconFor('createdAt')}
                    </button>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody onKeyDown={handleBodyKeyDown}>
                {visibleRows.map((customer) => {
                  const isSelected = activeSelectedIds.has(customer.id);
                  const isEditingPhone = editingId === customer.id;

                  return (
                    <TableRow
                      key={customer.id}
                      data-state={isSelected ? 'selected' : undefined}
                    >
                      <TableCell>
                        <Checkbox
                          aria-label={`Chọn ${customer.name}`}
                          checked={isSelected}
                          onCheckedChange={(checked) => toggleRow(customer.id, checked)}
                        />
                      </TableCell>
                      <TableCell>
                        <button
                          type="button"
                          onClick={(event) => {
                            sheetReturnFocusRef.current = event.currentTarget;
                            setQuickViewId(customer.id);
                          }}
                          className="inline-flex min-h-control-sm max-w-full cursor-pointer items-center rounded-sm text-left font-medium text-text transition-colors duration-(--ds-duration-fast) ease-standard hover:text-text-link focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring"
                        >
                          {customer.name}
                        </button>
                      </TableCell>
                      <TableCell className="whitespace-nowrap">{customer.contact}</TableCell>
                      <TableCell>
                        <Badge variant={CUSTOMER_STATUS_VARIANT[customer.status]}>
                          {CUSTOMER_STATUS_LABEL[customer.status]}
                        </Badge>
                      </TableCell>
                      <TableCell className="whitespace-nowrap">
                        <div className="flex items-center gap-2">
                          <Avatar name={customer.owner} size="sm" aria-hidden="true" />
                          <span>{customer.owner}</span>
                        </div>
                      </TableCell>
                      <TableCell>
                        {isEditingPhone ? (
                          <div className="space-y-1 py-0.5">
                            <Input
                              ref={phoneInputRef}
                              size="sm"
                              type="tel"
                              aria-label={`Số điện thoại của ${customer.name}`}
                              aria-invalid={phoneError ? true : undefined}
                              aria-describedby={phoneError ? phoneErrorId : undefined}
                              value={phoneDraft}
                              onChange={(event) => setPhoneDraft(event.target.value)}
                              onKeyDown={(event) => {
                                if (event.key === 'Enter') {
                                  event.preventDefault();
                                  event.stopPropagation();
                                  commitPhoneEdit(customer);
                                } else if (event.key === 'Escape') {
                                  event.preventDefault();
                                  event.stopPropagation();
                                  cancelPhoneEdit(true);
                                } else if (
                                  event.key === 'ArrowUp' ||
                                  event.key === 'ArrowDown'
                                ) {
                                  event.stopPropagation();
                                }
                              }}
                              onBlur={() => cancelPhoneEdit(false)}
                              className="w-36 font-mono"
                            />
                            {phoneError && (
                              <p
                                id={phoneErrorId}
                                className="text-xs text-status-danger"
                              >
                                {phoneError}
                              </p>
                            )}
                          </div>
                        ) : (
                          <button
                            ref={(el) => {
                              if (el) phoneButtonRefs.current.set(customer.id, el);
                              else phoneButtonRefs.current.delete(customer.id);
                            }}
                            type="button"
                            aria-label={`Sửa số điện thoại: ${customer.phone}`}
                            onClick={() => startPhoneEdit(customer)}
                            className={cn(
                              'inline-flex min-h-control-sm cursor-pointer items-center gap-1.5 rounded-sm px-1.5 font-mono text-table text-text whitespace-nowrap',
                              'transition-colors duration-(--ds-duration-fast) ease-standard hover:bg-surface-hover',
                              'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
                            )}
                          >
                            <span>{customer.phone}</span>
                            <Pencil aria-hidden="true" className="size-3 text-text-muted" />
                          </button>
                        )}
                      </TableCell>
                      <TableCell numeric>{formatVnd(customer.revenue)}</TableCell>
                      <TableCell className="tabular-nums whitespace-nowrap">
                        {formatDate(customer.createdAt)}
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          )}
        </div>
      )}

      <Sheet
        open={Boolean(quickViewCustomer)}
        onOpenChange={(open) => {
          if (!open) setQuickViewId(null);
        }}
      >
        {quickViewCustomer && (
          <SheetContent
            side="right"
            onCloseAutoFocus={(event) => {
              event.preventDefault();
              const target = sheetReturnFocusRef.current;
              sheetReturnFocusRef.current = null;
              if (target && document.contains(target)) {
                target.focus();
              }
            }}
          >
            <SheetHeader>
              <SheetTitle>{quickViewCustomer.name}</SheetTitle>
              <SheetDescription>Xem nhanh khách hàng</SheetDescription>
            </SheetHeader>

            <div className="space-y-4 overflow-y-auto py-2">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={CUSTOMER_STATUS_VARIANT[quickViewCustomer.status]}>
                  {CUSTOMER_STATUS_LABEL[quickViewCustomer.status]}
                </Badge>
                <span className="text-xs text-text-muted">{quickViewCustomer.industry}</span>
              </div>

              <dl className="grid grid-cols-1 gap-3 border-t border-border pt-4 text-sm">
                <div className="flex justify-between gap-4">
                  <dt className="text-text-muted">Người liên hệ</dt>
                  <dd className="text-right font-medium text-text">
                    {quickViewCustomer.contact}
                  </dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-text-muted">Số điện thoại</dt>
                  <dd className="text-right font-mono text-text">
                    {quickViewCustomer.phone}
                  </dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-text-muted">Thư điện tử</dt>
                  <dd className="truncate text-right text-text">
                    {quickViewCustomer.email}
                  </dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-text-muted">Người phụ trách</dt>
                  <dd className="text-right text-text">{quickViewCustomer.owner}</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-text-muted">Doanh thu</dt>
                  <dd className="text-right font-medium tabular-nums text-text">
                    {formatVnd(quickViewCustomer.revenue)}
                  </dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-text-muted">Ngày tạo</dt>
                  <dd className="text-right tabular-nums text-text">
                    {formatDate(quickViewCustomer.createdAt)}
                  </dd>
                </div>
                <div className="space-y-1 border-t border-border pt-3">
                  <dt className="text-text-muted">Địa chỉ</dt>
                  <dd className="text-text">{quickViewCustomer.address}</dd>
                </div>
                {quickViewCustomer.note && (
                  <div className="space-y-1">
                    <dt className="text-text-muted">Ghi chú</dt>
                    <dd className="text-text">{quickViewCustomer.note}</dd>
                  </div>
                )}
              </dl>
            </div>

            <SheetFooter className="border-t border-border pt-4">
              <Button variant="primary" asChild>
                <a href={detailHref(quickViewCustomer.id)}>
                  <ExternalLink aria-hidden="true" className="size-4" />
                  Mở trang chi tiết
                </a>
              </Button>
            </SheetFooter>
          </SheetContent>
        )}
      </Sheet>
    </div>
  );
}
