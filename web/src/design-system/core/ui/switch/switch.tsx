'use client';

import type { ComponentProps } from 'react';
import { Switch as SwitchPrimitive } from 'radix-ui';
import { cn } from '../../lib/utils';

export interface SwitchProps extends ComponentProps<typeof SwitchPrimitive.Root> {
  size?: 'sm' | 'md';
}

export function Switch({ className, size = 'md', ...props }: SwitchProps) {
  if (size === 'sm') {
    return (
      <SwitchPrimitive.Root
        className={cn(
          'group inline-flex h-6 w-9 shrink-0 cursor-pointer items-center justify-center rounded-full',
          'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
          'disabled:cursor-not-allowed disabled:opacity-50',
          className,
        )}
        {...props}
      >
        <span
          className={cn(
            'flex h-5 w-9 items-center rounded-full border border-border-strong bg-surface-muted p-0.5',
            'transition-colors duration-(--ds-duration-fast) ease-standard',
            'group-data-[state=checked]:border-action-primary group-data-[state=checked]:bg-action-primary',
          )}
        >
          <SwitchPrimitive.Thumb
            className={cn(
              'pointer-events-none block size-3.5 rounded-full',
              'transition-colors duration-(--ds-duration-fast) ease-standard',
              'data-[state=unchecked]:translate-x-0 data-[state=unchecked]:bg-text-muted',
              'data-[state=checked]:translate-x-4 data-[state=checked]:bg-action-primary-text',
            )}
          />
        </span>
      </SwitchPrimitive.Root>
    );
  }

  return (
    <SwitchPrimitive.Root
      className={cn(
        'group inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full border border-border-strong bg-surface-muted p-0.5',
        'transition-colors duration-(--ds-duration-fast) ease-standard',
        'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
        'disabled:cursor-not-allowed disabled:opacity-50',
        'data-[state=checked]:border-action-primary data-[state=checked]:bg-action-primary',
        className,
      )}
      {...props}
    >
      <SwitchPrimitive.Thumb
        className={cn(
          'pointer-events-none block size-4.5 rounded-full',
          'transition-colors duration-(--ds-duration-fast) ease-standard',
          'data-[state=unchecked]:translate-x-0 data-[state=unchecked]:bg-text-muted',
          'data-[state=checked]:translate-x-5 data-[state=checked]:bg-action-primary-text',
        )}
      />
    </SwitchPrimitive.Root>
  );
}
