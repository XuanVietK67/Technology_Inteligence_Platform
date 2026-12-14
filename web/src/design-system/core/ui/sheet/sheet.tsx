'use client';

import type { ComponentProps } from 'react';
import { X } from 'lucide-react';
import { Dialog as DialogPrimitive } from 'radix-ui';
import { messages } from '../../i18n/locale';
import { cn } from '../../lib/utils';
import { IconButton } from '../icon-button/icon-button';
import { sheetContentVariants, type SheetContentVariantProps } from './sheet-variants';

export const Sheet = DialogPrimitive.Root;
export const SheetTrigger = DialogPrimitive.Trigger;
export const SheetClose = DialogPrimitive.Close;
export const SheetPortal = DialogPrimitive.Portal;

export type SheetOverlayProps = ComponentProps<typeof DialogPrimitive.Overlay>;

export function SheetOverlay({ className, ...props }: SheetOverlayProps) {
  return (
    <DialogPrimitive.Overlay
      className={cn('fixed inset-0 z-50 bg-overlay', className)}
      {...props}
    />
  );
}

export interface SheetContentProps
  extends ComponentProps<typeof DialogPrimitive.Content>,
    SheetContentVariantProps {
  showCloseButton?: boolean;
  closeLabel?: string;
}

export function SheetContent({
  className,
  side = 'right',
  showCloseButton = true,
  closeLabel = messages.sheet.close,
  children,
  ...props
}: SheetContentProps) {
  return (
    <SheetPortal>
      <SheetOverlay />
      <DialogPrimitive.Content
        className={cn(sheetContentVariants({ side }), className)}
        {...props}
      >
        {children}
        {showCloseButton && (
          <DialogPrimitive.Close asChild>
            <IconButton
              variant="ghost"
              size="sm"
              aria-label={closeLabel}
              className="absolute top-3 right-3"
            >
              <X aria-hidden="true" />
            </IconButton>
          </DialogPrimitive.Close>
        )}
      </DialogPrimitive.Content>
    </SheetPortal>
  );
}

export type SheetHeaderProps = ComponentProps<'div'>;

export function SheetHeader({ className, ...props }: SheetHeaderProps) {
  return (
    <div
      className={cn('flex flex-col gap-1.5 pr-8 text-left', className)}
      {...props}
    />
  );
}

export type SheetFooterProps = ComponentProps<'div'>;

export function SheetFooter({ className, ...props }: SheetFooterProps) {
  return (
    <div
      className={cn('mt-auto flex flex-col-reverse gap-2 sm:flex-row sm:justify-end', className)}
      {...props}
    />
  );
}

export type SheetTitleProps = ComponentProps<typeof DialogPrimitive.Title>;

export function SheetTitle({ className, ...props }: SheetTitleProps) {
  return (
    <DialogPrimitive.Title
      className={cn('text-lg font-semibold leading-snug text-text', className)}
      {...props}
    />
  );
}

export type SheetDescriptionProps = ComponentProps<typeof DialogPrimitive.Description>;

export function SheetDescription({ className, ...props }: SheetDescriptionProps) {
  return (
    <DialogPrimitive.Description
      className={cn('text-sm text-text-muted', className)}
      {...props}
    />
  );
}
