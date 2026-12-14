'use client';

import type { ComponentProps } from 'react';
import { Tooltip as TooltipPrimitive } from 'radix-ui';
import { cn } from '../../lib/utils';

export type TooltipProviderProps = ComponentProps<typeof TooltipPrimitive.Provider>;

export function TooltipProvider({ delayDuration = 300, ...props }: TooltipProviderProps) {
  return <TooltipPrimitive.Provider delayDuration={delayDuration} {...props} />;
}

export interface TooltipProps extends ComponentProps<typeof TooltipPrimitive.Root> {
  delayDuration?: number;
}

export function Tooltip({ delayDuration = 300, ...props }: TooltipProps) {
  return (
    <TooltipPrimitive.Provider delayDuration={delayDuration}>
      <TooltipPrimitive.Root {...props} />
    </TooltipPrimitive.Provider>
  );
}

export const TooltipTrigger = TooltipPrimitive.Trigger;

export interface TooltipContentProps extends ComponentProps<typeof TooltipPrimitive.Content> {
  shortcut?: string;
}

export function TooltipContent({
  className,
  sideOffset = 6,
  shortcut,
  children,
  ...props
}: TooltipContentProps) {
  return (
    <TooltipPrimitive.Portal>
      <TooltipPrimitive.Content
        sideOffset={sideOffset}
        className={cn(
          'z-50 inline-flex max-w-xs items-center gap-2 rounded-md bg-surface-inverse px-2.5 py-1.5 text-xs font-medium text-text-inverse shadow-md',
          className,
        )}
        {...props}
      >
        <span>{children}</span>
        {shortcut && (
          <kbd className="rounded-sm border border-text-inverse/30 px-1 py-0.5 font-mono text-xs leading-none text-text-inverse">
            {shortcut}
          </kbd>
        )}
      </TooltipPrimitive.Content>
    </TooltipPrimitive.Portal>
  );
}
