'use client';

import { AlertCircle, AlertTriangle, CheckCircle2, Info, Loader2 } from 'lucide-react';
import { Toaster as SonnerToaster, type ToasterProps as SonnerToasterProps } from 'sonner';
import { messages } from '../../i18n/locale';
import { cn } from '../../lib/utils';

export type ToasterProps = SonnerToasterProps;

const DEFAULT_TOAST_CLASSNAMES: NonNullable<
  NonNullable<SonnerToasterProps['toastOptions']>['classNames']
> = {
  toast: [
    'group pointer-events-auto flex w-full items-start gap-3 rounded-lg border border-border bg-surface-raised p-4 text-sm text-text shadow-lg',
    'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
  ].join(' '),
  content: 'flex min-w-0 flex-1 flex-col gap-1',
  title: 'font-medium text-text',
  description: 'text-xs text-text-muted',
  icon: 'mt-0.5 flex size-4 shrink-0 items-center justify-center',
  actionButton: [
    'ml-auto inline-flex min-h-control-sm shrink-0 cursor-pointer items-center justify-center rounded-md',
    'bg-action-primary px-2.5 py-1 text-xs font-medium text-action-primary-text',
    'transition-colors duration-(--ds-duration-fast) ease-standard hover:bg-action-primary-hover',
    'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
  ].join(' '),
  cancelButton: [
    'inline-flex min-h-control-sm shrink-0 cursor-pointer items-center justify-center rounded-md',
    'border border-border-strong bg-surface-raised px-2.5 py-1 text-xs font-medium text-text',
    'transition-colors duration-(--ds-duration-fast) ease-standard hover:bg-surface-hover',
    'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
  ].join(' '),
  closeButton: [
    'inline-flex size-6 cursor-pointer items-center justify-center rounded-md',
    'border border-border bg-surface-raised text-text-muted',
    'transition-colors duration-(--ds-duration-fast) ease-standard hover:bg-surface-hover hover:text-text',
    'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
  ].join(' '),
  success: 'border-status-success',
  error: 'border-status-danger',
  warning: 'border-status-warning',
  info: 'border-status-info',
};

export function Toaster({
  containerAriaLabel = messages.toast.region,
  position = 'bottom-right',
  toastOptions,
  icons,
  ...props
}: ToasterProps) {
  const mergedClassNames = {
    toast: cn(DEFAULT_TOAST_CLASSNAMES.toast, toastOptions?.classNames?.toast),
    content: cn(DEFAULT_TOAST_CLASSNAMES.content, toastOptions?.classNames?.content),
    title: cn(DEFAULT_TOAST_CLASSNAMES.title, toastOptions?.classNames?.title),
    description: cn(DEFAULT_TOAST_CLASSNAMES.description, toastOptions?.classNames?.description),
    icon: cn(DEFAULT_TOAST_CLASSNAMES.icon, toastOptions?.classNames?.icon),
    actionButton: cn(
      DEFAULT_TOAST_CLASSNAMES.actionButton,
      toastOptions?.classNames?.actionButton,
    ),
    cancelButton: cn(
      DEFAULT_TOAST_CLASSNAMES.cancelButton,
      toastOptions?.classNames?.cancelButton,
    ),
    closeButton: cn(DEFAULT_TOAST_CLASSNAMES.closeButton, toastOptions?.classNames?.closeButton),
    success: cn(DEFAULT_TOAST_CLASSNAMES.success, toastOptions?.classNames?.success),
    error: cn(DEFAULT_TOAST_CLASSNAMES.error, toastOptions?.classNames?.error),
    warning: cn(DEFAULT_TOAST_CLASSNAMES.warning, toastOptions?.classNames?.warning),
    info: cn(DEFAULT_TOAST_CLASSNAMES.info, toastOptions?.classNames?.info),
  };

  return (
    <SonnerToaster
      containerAriaLabel={containerAriaLabel}
      position={position}
      icons={{
        success: <CheckCircle2 aria-hidden="true" className="size-4 text-status-success" />,
        error: <AlertCircle aria-hidden="true" className="size-4 text-status-danger" />,
        warning: <AlertTriangle aria-hidden="true" className="size-4 text-status-warning" />,
        info: <Info aria-hidden="true" className="size-4 text-status-info" />,
        loading: <Loader2 aria-hidden="true" className="size-4 animate-spin text-text-muted motion-reduce:animate-none" />,
        ...icons,
      }}
      toastOptions={{
        closeButtonAriaLabel: messages.toast.close,
        ...toastOptions,
        unstyled: true,
        classNames: {
          ...toastOptions?.classNames,
          ...mergedClassNames,
        },
      }}
      {...props}
    />
  );
}
