'use client';

import { ChevronLeft, ChevronRight } from 'lucide-react';
import { messages } from '../../i18n/locale';
import { getPageItems } from '../../lib/pagination';
import { cn } from '../../lib/utils';
import { Button } from '../button/button';
import { IconButton } from '../icon-button/icon-button';

export interface PaginationProps {
  page: number;
  pageCount: number;
  onPageChange: (page: number) => void;
  className?: string;
}

export function Pagination({
  page,
  pageCount,
  onPageChange,
  className,
}: PaginationProps) {
  const items = getPageItems(page, pageCount);

  return (
    <nav aria-label={messages.pagination.label} className={cn('flex flex-wrap items-center gap-1', className)}>
      <IconButton
        aria-label={messages.pagination.previous}
        variant="outline"
        size="sm"
        disabled={page <= 1}
        onClick={() => onPageChange(page - 1)}
      >
        <ChevronLeft aria-hidden="true" />
      </IconButton>

      {items.map((item, idx) =>
        item === 'ellipsis' ? (
          <span
            key={`ellipsis-${idx}`}
            aria-hidden="true"
            className="inline-flex size-control-sm items-center justify-center text-sm text-text-muted select-none"
          >
            …
          </span>
        ) : (
          <Button
            key={item}
            variant={item === page ? 'primary' : 'outline'}
            size="sm"
            aria-label={messages.pagination.page(item)}
            aria-current={item === page ? 'page' : undefined}
            onClick={() => onPageChange(item)}
            className="min-w-control-sm px-2 tabular-nums"
          >
            {item}
          </Button>
        ),
      )}

      <IconButton
        aria-label={messages.pagination.next}
        variant="outline"
        size="sm"
        disabled={page >= pageCount}
        onClick={() => onPageChange(page + 1)}
      >
        <ChevronRight aria-hidden="true" />
      </IconButton>
    </nav>
  );
}
