'use client';

import type { ComponentProps } from 'react';
import { Check, Minus } from 'lucide-react';
import { Checkbox as CheckboxPrimitive } from 'radix-ui';
import { cn } from '../../lib/utils';

export type CheckboxProps = ComponentProps<typeof CheckboxPrimitive.Root>;

export function Checkbox({ className, ...props }: CheckboxProps) {
  return (
    <CheckboxPrimitive.Root
      className={cn(
        'group inline-flex size-6 shrink-0 cursor-pointer items-center justify-center rounded-sm',
        'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
        'disabled:cursor-not-allowed disabled:opacity-50',
        className,
      )}
      {...props}
    >
      <span
        className={cn(
          'flex size-4 items-center justify-center rounded-sm border border-border-strong bg-surface-raised text-action-primary-text',
          'transition-colors duration-(--ds-duration-fast) ease-standard',
          'group-data-[state=checked]:border-action-primary group-data-[state=checked]:bg-action-primary',
          'group-data-[state=indeterminate]:border-action-primary group-data-[state=indeterminate]:bg-action-primary',
          'group-aria-invalid:border-status-danger',
        )}
      >
        <CheckboxPrimitive.Indicator className="flex items-center justify-center text-current">
          <Check aria-hidden="true" className="hidden size-3 group-data-[state=checked]:block" />
          <Minus aria-hidden="true" className="hidden size-3 group-data-[state=indeterminate]:block" />
        </CheckboxPrimitive.Indicator>
      </span>
    </CheckboxPrimitive.Root>
  );
}
