'use client';

import { useRef, useState, type FormEvent } from 'react';
import { MoreHorizontal, Pencil, Trash2 } from 'lucide-react';
import { formatDate, formatDateTime, formatNumber, formatVnd } from '../../../../core/lib/format';
import { Avatar } from '../../../../core/ui/avatar/avatar';
import { Badge } from '../../../../core/ui/badge/badge';
import { Button } from '../../../../core/ui/button/button';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '../../../../core/ui/dialog/alert-dialog';
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '../../../../core/ui/dialog/dialog';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '../../../../core/ui/dropdown-menu/dropdown-menu';
import { Field } from '../../../../core/ui/field/field';
import { Input } from '../../../../core/ui/input/input';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '../../../../core/ui/table/table';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../../../core/ui/tabs/tabs';
import { toast } from '../../../../core/ui/toast/toast';
import {
  CUSTOMER_STATUS_LABEL,
  CUSTOMER_STATUS_VARIANT,
  ORDER_STATUS_LABEL,
  ORDER_STATUS_VARIANT,
  isValidPhone,
  type Customer,
  type CustomerActivity,
  type CustomerOrder,
} from './record-utils';

export interface RecordDetailProps {
  customer: Customer;
  orders: CustomerOrder[];
  activities: CustomerActivity[];
  onUpdate?: (patch: Pick<Customer, 'name' | 'contact' | 'phone' | 'email' | 'address'>) => void;
  onDelete?: (customerId: string) => void;
}

interface EditErrors {
  name?: string;
  contact?: string;
  phone?: string;
}

export function RecordDetail({
  customer,
  orders,
  activities,
  onUpdate,
  onDelete,
}: RecordDetailProps) {
  const [editOpen, setEditOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);

  const [name, setName] = useState(customer.name);
  const [contact, setContact] = useState(customer.contact);
  const [phone, setPhone] = useState(customer.phone);
  const [email, setEmail] = useState(customer.email);
  const [address, setAddress] = useState(customer.address);
  const [errors, setErrors] = useState<EditErrors>({});

  const nameRef = useRef<HTMLInputElement | null>(null);
  const contactRef = useRef<HTMLInputElement | null>(null);
  const phoneRef = useRef<HTMLInputElement | null>(null);
  const moreTriggerRef = useRef<HTMLButtonElement | null>(null);
  const cancelDeleteRef = useRef<HTMLButtonElement | null>(null);

  function resetFormFromCustomer() {
    setName(customer.name);
    setContact(customer.contact);
    setPhone(customer.phone);
    setEmail(customer.email);
    setAddress(customer.address);
    setErrors({});
  }

  function validateField(field: keyof EditErrors, value: string): string | undefined {
    if (field === 'name') {
      return value.trim() ? undefined : 'Nhập tên khách hàng';
    }
    if (field === 'contact') {
      return value.trim() ? undefined : 'Nhập tên người liên hệ';
    }
    if (field === 'phone') {
      return isValidPhone(value) ? undefined : 'Số điện thoại cần 10 chữ số';
    }
    return undefined;
  }

  function handleEditSubmit(event: FormEvent) {
    event.preventDefault();
    const nextErrors: EditErrors = {
      name: validateField('name', name),
      contact: validateField('contact', contact),
      phone: validateField('phone', phone),
    };
    setErrors(nextErrors);

    if (nextErrors.name) {
      nameRef.current?.focus();
      return;
    }
    if (nextErrors.contact) {
      contactRef.current?.focus();
      return;
    }
    if (nextErrors.phone) {
      phoneRef.current?.focus();
      return;
    }

    onUpdate?.({
      name: name.trim(),
      contact: contact.trim(),
      phone: phone.trim(),
      email: email.trim(),
      address: address.trim(),
    });
    setEditOpen(false);
    toast.success('Đã cập nhật thông tin khách hàng');
  }

  function handleConfirmDelete() {
    onDelete?.(customer.id);
    setDeleteOpen(false);
    toast.success(`Đã xóa khách hàng ${customer.name}`);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border pb-4">
        <div className="flex min-w-0 items-center gap-3">
          <Avatar name={customer.name} size="md" aria-hidden="true" />
          <div className="flex min-w-0 flex-wrap items-center gap-2">
            <Badge variant={CUSTOMER_STATUS_VARIANT[customer.status]}>
              {CUSTOMER_STATUS_LABEL[customer.status]}
            </Badge>
            <p className="text-sm text-text-muted">
              {customer.industry} · MST {customer.taxCode}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Dialog
            open={editOpen}
            onOpenChange={(open) => {
              setEditOpen(open);
              if (open) resetFormFromCustomer();
            }}
          >
            <DialogTrigger asChild>
              <Button variant="secondary">
                <Pencil aria-hidden="true" className="size-4" />
                Sửa thông tin
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Sửa thông tin khách hàng</DialogTitle>
                <DialogDescription>
                  Cập nhật thông tin liên hệ và địa chỉ của doanh nghiệp.
                </DialogDescription>
              </DialogHeader>

              <form onSubmit={handleEditSubmit} noValidate className="space-y-4">
                <Field label="Tên khách hàng" required error={errors.name}>
                  {(controlProps) => (
                    <Input
                      {...controlProps}
                      ref={nameRef}
                      value={name}
                      onChange={(event) => setName(event.target.value)}
                      onBlur={() =>
                        setErrors((prev) => ({
                          ...prev,
                          name: validateField('name', name),
                        }))
                      }
                    />
                  )}
                </Field>

                <Field label="Người liên hệ" required error={errors.contact}>
                  {(controlProps) => (
                    <Input
                      {...controlProps}
                      ref={contactRef}
                      value={contact}
                      onChange={(event) => setContact(event.target.value)}
                      onBlur={() =>
                        setErrors((prev) => ({
                          ...prev,
                          contact: validateField('contact', contact),
                        }))
                      }
                    />
                  )}
                </Field>

                <Field
                  label="Số điện thoại"
                  required
                  hint="Gồm 10 chữ số, bắt đầu bằng 0."
                  error={errors.phone}
                >
                  {(controlProps) => (
                    <Input
                      {...controlProps}
                      ref={phoneRef}
                      type="tel"
                      value={phone}
                      onChange={(event) => setPhone(event.target.value)}
                      onBlur={() =>
                        setErrors((prev) => ({
                          ...prev,
                          phone: validateField('phone', phone),
                        }))
                      }
                    />
                  )}
                </Field>

                <Field label="Thư điện tử">
                  {(controlProps) => (
                    <Input
                      {...controlProps}
                      type="email"
                      value={email}
                      onChange={(event) => setEmail(event.target.value)}
                    />
                  )}
                </Field>

                <Field label="Địa chỉ">
                  {(controlProps) => (
                    <Input
                      {...controlProps}
                      value={address}
                      onChange={(event) => setAddress(event.target.value)}
                    />
                  )}
                </Field>

                <DialogFooter>
                  <DialogClose asChild>
                    <Button variant="outline">Hủy</Button>
                  </DialogClose>
                  <Button type="submit" variant="primary">
                    Lưu thay đổi
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>

          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button ref={moreTriggerRef} variant="outline">
                <MoreHorizontal aria-hidden="true" className="size-4" />
                Thao tác khác
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem
                variant="danger"
                onSelect={() => setDeleteOpen(true)}
              >
                <Trash2 aria-hidden="true" />
                Xóa khách hàng
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="min-w-0 lg:col-span-2">
          <Tabs defaultValue="overview">
            <TabsList>
              <TabsTrigger value="overview">Tổng quan</TabsTrigger>
              <TabsTrigger value="orders">Đơn hàng</TabsTrigger>
              <TabsTrigger value="activity">Hoạt động</TabsTrigger>
            </TabsList>

            <TabsContent value="overview">
              <section
                aria-labelledby="customer-info-heading"
                className="rounded-lg border border-border bg-surface-raised p-4"
              >
                <h2
                  id="customer-info-heading"
                  className="mb-4 text-base font-semibold text-text"
                >
                  Thông tin doanh nghiệp
                </h2>
                <dl className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-2">
                  <div>
                    <dt className="text-text-muted">Người liên hệ</dt>
                    <dd className="mt-0.5 font-medium text-text">{customer.contact}</dd>
                  </div>
                  <div>
                    <dt className="text-text-muted">Số điện thoại</dt>
                    <dd className="mt-0.5 font-mono text-text">{customer.phone}</dd>
                  </div>
                  <div>
                    <dt className="text-text-muted">Thư điện tử</dt>
                    <dd className="mt-0.5 break-all text-text">{customer.email}</dd>
                  </div>
                  <div>
                    <dt className="text-text-muted">Mã số thuế</dt>
                    <dd className="mt-0.5 font-mono text-text">{customer.taxCode}</dd>
                  </div>
                  <div>
                    <dt className="text-text-muted">Ngành nghề</dt>
                    <dd className="mt-0.5 text-text">{customer.industry}</dd>
                  </div>
                  <div>
                    <dt className="text-text-muted">Ngày tạo hồ sơ</dt>
                    <dd className="mt-0.5 tabular-nums text-text">
                      {formatDate(customer.createdAt)}
                    </dd>
                  </div>
                  <div className="sm:col-span-2">
                    <dt className="text-text-muted">Địa chỉ</dt>
                    <dd className="mt-0.5 text-text">{customer.address}</dd>
                  </div>
                  {customer.note && (
                    <div className="sm:col-span-2">
                      <dt className="text-text-muted">Ghi chú nội bộ</dt>
                      <dd className="mt-0.5 text-text">{customer.note}</dd>
                    </div>
                  )}
                </dl>
              </section>
            </TabsContent>

            <TabsContent value="orders">
              <Table label="Đơn hàng của khách hàng">
                <TableHeader>
                  <TableRow>
                    <TableHead>Mã đơn</TableHead>
                    <TableHead>Ngày đặt</TableHead>
                    <TableHead>Trạng thái</TableHead>
                    <TableHead numeric>Số tiền</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {orders.map((order) => (
                    <TableRow key={order.id}>
                      <TableCell className="font-mono font-medium">{order.id}</TableCell>
                      <TableCell className="tabular-nums whitespace-nowrap">
                        {formatDate(order.date)}
                      </TableCell>
                      <TableCell>
                        <Badge variant={ORDER_STATUS_VARIANT[order.status]}>
                          {ORDER_STATUS_LABEL[order.status]}
                        </Badge>
                      </TableCell>
                      <TableCell numeric>{formatVnd(order.amount)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TabsContent>

            <TabsContent value="activity">
              <section
                aria-labelledby="customer-activity-heading"
                className="rounded-lg border border-border bg-surface-raised p-4"
              >
                <h2
                  id="customer-activity-heading"
                  className="mb-3 text-base font-semibold text-text"
                >
                  Lịch sử hoạt động
                </h2>
                <ol className="divide-y divide-border">
                  {activities.map((item) => (
                    <li key={item.id} className="space-y-1 py-3 first:pt-0 last:pb-0">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-text-muted">
                        <span className="font-medium text-text">{item.actor}</span>
                        <time dateTime={item.timestamp} className="tabular-nums">
                          {formatDateTime(item.timestamp)}
                        </time>
                      </div>
                      <p className="text-sm text-text">{item.summary}</p>
                    </li>
                  ))}
                </ol>
              </section>
            </TabsContent>
          </Tabs>
        </div>

        <div className="space-y-4">
          <section
            aria-labelledby="summary-heading"
            className="rounded-lg border border-border bg-surface-raised p-4"
          >
            <h2 id="summary-heading" className="mb-3 text-base font-semibold text-text">
              Tóm tắt hợp tác
            </h2>
            <dl className="space-y-3 text-sm">
              <div className="flex items-baseline justify-between gap-2">
                <dt className="text-text-muted">Tổng doanh thu</dt>
                <dd className="text-base font-semibold tabular-nums text-text">
                  {formatVnd(customer.revenue)}
                </dd>
              </div>
              <div className="flex items-baseline justify-between gap-2">
                <dt className="text-text-muted">Số đơn hàng</dt>
                <dd className="font-medium tabular-nums text-text">
                  {formatNumber(orders.length)}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-2 border-t border-border pt-3">
                <dt className="text-text-muted">Người phụ trách</dt>
                <dd className="flex items-center gap-2 font-medium text-text">
                  <Avatar name={customer.owner} size="sm" aria-hidden="true" />
                  <span>{customer.owner}</span>
                </dd>
              </div>
            </dl>
          </section>
        </div>
      </div>

      <AlertDialog open={deleteOpen} onOpenChange={setDeleteOpen}>
        <AlertDialogContent
          onOpenAutoFocus={(event) => {
            event.preventDefault();
            cancelDeleteRef.current?.focus();
          }}
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            moreTriggerRef.current?.focus();
          }}
        >
          <AlertDialogHeader>
            <AlertDialogTitle>Xóa khách hàng?</AlertDialogTitle>
            <AlertDialogDescription>
              Hành động này không thể hoàn tác. Hồ sơ {customer.name} và toàn bộ thông tin liên hệ sẽ bị xóa khỏi hệ thống.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel ref={cancelDeleteRef}>Hủy</AlertDialogCancel>
            <AlertDialogAction variant="danger" onClick={handleConfirmDelete}>
              Xóa khách hàng
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
