'use client';

import type { ComponentProps } from 'react';
import { AlertDialog as AlertDialogPrimitive } from 'radix-ui';
import { cn } from '../../lib/utils';
import { buttonVariants, type ButtonVariantProps } from '../button/button-variants';
import { dialogContentVariants, type DialogContentVariantProps } from './dialog-variants';

export const AlertDialog = AlertDialogPrimitive.Root;
export const AlertDialogTrigger = AlertDialogPrimitive.Trigger;
export const AlertDialogPortal = AlertDialogPrimitive.Portal;

export type AlertDialogOverlayProps = ComponentProps<typeof AlertDialogPrimitive.Overlay>;

export function AlertDialogOverlay({ className, ...props }: AlertDialogOverlayProps) {
  return (
    <AlertDialogPrimitive.Overlay
      className={cn('fixed inset-0 z-50 bg-overlay', className)}
      {...props}
    />
  );
}

export interface AlertDialogContentProps
  extends ComponentProps<typeof AlertDialogPrimitive.Content>,
    DialogContentVariantProps {}

export function AlertDialogContent({
  className,
  size = 'sm',
  ...props
}: AlertDialogContentProps) {
  return (
    <AlertDialogPortal>
      <AlertDialogOverlay />
      <AlertDialogPrimitive.Content
        className={cn(dialogContentVariants({ size }), className)}
        {...props}
      />
    </AlertDialogPortal>
  );
}

export type AlertDialogHeaderProps = ComponentProps<'div'>;

export function AlertDialogHeader({ className, ...props }: AlertDialogHeaderProps) {
  return <div className={cn('flex flex-col gap-1.5 text-left', className)} {...props} />;
}

export type AlertDialogFooterProps = ComponentProps<'div'>;

export function AlertDialogFooter({ className, ...props }: AlertDialogFooterProps) {
  return (
    <div
      className={cn('flex flex-col-reverse gap-2 sm:flex-row sm:justify-end', className)}
      {...props}
    />
  );
}

export type AlertDialogTitleProps = ComponentProps<typeof AlertDialogPrimitive.Title>;

export function AlertDialogTitle({ className, ...props }: AlertDialogTitleProps) {
  return (
    <AlertDialogPrimitive.Title
      className={cn('text-lg font-semibold leading-snug text-text', className)}
      {...props}
    />
  );
}

export type AlertDialogDescriptionProps = ComponentProps<
  typeof AlertDialogPrimitive.Description
>;

export function AlertDialogDescription({ className, ...props }: AlertDialogDescriptionProps) {
  return (
    <AlertDialogPrimitive.Description
      className={cn('text-sm text-text-muted', className)}
      {...props}
    />
  );
}

export interface AlertDialogActionProps
  extends ComponentProps<typeof AlertDialogPrimitive.Action>,
    ButtonVariantProps {}

export function AlertDialogAction({
  className,
  variant = 'danger',
  size = 'md',
  type = 'button',
  ...props
}: AlertDialogActionProps) {
  return (
    <AlertDialogPrimitive.Action
      type={type}
      className={cn(buttonVariants({ variant, size }), className)}
      {...props}
    />
  );
}

export interface AlertDialogCancelProps
  extends ComponentProps<typeof AlertDialogPrimitive.Cancel>,
    ButtonVariantProps {}

export function AlertDialogCancel({
  className,
  variant = 'outline',
  size = 'md',
  type = 'button',
  ...props
}: AlertDialogCancelProps) {
  return (
    <AlertDialogPrimitive.Cancel
      type={type}
      className={cn(buttonVariants({ variant, size }), className)}
      {...props}
    />
  );
}
