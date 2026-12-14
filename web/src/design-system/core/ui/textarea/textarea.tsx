import type { ComponentProps } from 'react';
import { cn } from '../../lib/utils';

export type TextareaProps = ComponentProps<'textarea'>;

export function Textarea({ className, ...props }: TextareaProps) {
  return (
    <textarea
      className={cn(
        'min-h-20 w-full min-w-0 resize-y rounded-md border border-border-strong bg-surface-raised px-control-x py-2 text-sm text-text',
        'placeholder:text-text-muted',
        'transition-colors duration-(--ds-duration-fast) ease-standard',
        'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
        'disabled:cursor-not-allowed disabled:opacity-50',
        'read-only:bg-surface-muted',
        'aria-invalid:border-status-danger',
        className,
      )}
      {...props}
    />
  );
}
