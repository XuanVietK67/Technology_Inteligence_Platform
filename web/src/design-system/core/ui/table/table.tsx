import type { ComponentProps } from 'react';
import { cn } from '../../lib/utils';

export interface TableProps extends ComponentProps<'table'> {
  label: string;
  wrapperClassName?: string;
}

export function Table({ label, className, wrapperClassName, ...props }: TableProps) {
  return (
    <div
      role="region"
      aria-label={label}
      // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex
      tabIndex={0}
      className={cn(
        'w-full overflow-x-auto rounded-md border border-border bg-surface-raised',
        'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
        wrapperClassName,
      )}
    >
      <table className={cn('w-full border-collapse text-table text-text', className)} {...props} />
    </div>
  );
}

export type TableHeaderProps = ComponentProps<'thead'>;

export function TableHeader({ className, ...props }: TableHeaderProps) {
  return (
    <thead
      className={cn('bg-surface-muted [&_tr]:border-b [&_tr]:border-border', className)}
      {...props}
    />
  );
}

export type TableBodyProps = ComponentProps<'tbody'>;

export function TableBody({ className, ...props }: TableBodyProps) {
  return <tbody className={cn('[&_tr:last-child]:border-0', className)} {...props} />;
}

export type TableFooterProps = ComponentProps<'tfoot'>;

export function TableFooter({ className, ...props }: TableFooterProps) {
  return (
    <tfoot
      className={cn(
        'border-t border-border bg-surface-muted font-medium [&>tr]:last:border-b-0',
        className,
      )}
      {...props}
    />
  );
}

export type TableRowProps = ComponentProps<'tr'>;

export function TableRow({ className, ...props }: TableRowProps) {
  return (
    <tr
      className={cn(
        'h-row border-b border-border transition-colors duration-(--ds-duration-fast) ease-standard',
        'hover:bg-surface-hover data-[state=selected]:bg-surface-selected',
        className,
      )}
      {...props}
    />
  );
}

export interface TableHeadProps extends ComponentProps<'th'> {
  numeric?: boolean;
}

export function TableHead({ className, numeric = false, scope = 'col', ...props }: TableHeadProps) {
  return (
    <th
      scope={scope}
      className={cn(
        'px-control-x py-2 align-middle text-left text-xs font-medium whitespace-normal text-text-muted',
        numeric && 'text-right tabular-nums',
        className,
      )}
      {...props}
    />
  );
}

export interface TableCellProps extends ComponentProps<'td'> {
  numeric?: boolean;
}

export function TableCell({ className, numeric = false, ...props }: TableCellProps) {
  return (
    <td
      className={cn(
        'h-row px-control-x py-1.5 align-middle text-table text-text',
        numeric && 'text-right tabular-nums whitespace-nowrap',
        className,
      )}
      {...props}
    />
  );
}

export type TableCaptionProps = ComponentProps<'caption'>;

export function TableCaption({ className, ...props }: TableCaptionProps) {
  return <caption className={cn('mt-2 text-xs text-text-muted', className)} {...props} />;
}
