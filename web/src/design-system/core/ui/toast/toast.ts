'use client';

import { toast as sonnerToast, type ExternalToast } from 'sonner';

export const ACTION_TOAST_DURATION = 10_000;

function withActionDuration(data?: ExternalToast): ExternalToast | undefined {
  if (data?.action !== undefined && data.duration === undefined) {
    return { ...data, duration: ACTION_TOAST_DURATION };
  }
  return data;
}

type ToastFn = typeof sonnerToast;

export const toast: ToastFn = Object.assign(
  (message: Parameters<ToastFn>[0], data?: ExternalToast) =>
    sonnerToast(message, withActionDuration(data)),
  {
    success: (message: Parameters<ToastFn['success']>[0], data?: ExternalToast) =>
      sonnerToast.success(message, withActionDuration(data)),
    info: (message: Parameters<ToastFn['info']>[0], data?: ExternalToast) =>
      sonnerToast.info(message, withActionDuration(data)),
    warning: (message: Parameters<ToastFn['warning']>[0], data?: ExternalToast) =>
      sonnerToast.warning(message, withActionDuration(data)),
    error: (message: Parameters<ToastFn['error']>[0], data?: ExternalToast) =>
      sonnerToast.error(message, withActionDuration(data)),
    message: (message: Parameters<ToastFn['message']>[0], data?: ExternalToast) =>
      sonnerToast.message(message, withActionDuration(data)),
    custom: (jsx: Parameters<ToastFn['custom']>[0], data?: ExternalToast) =>
      sonnerToast.custom(jsx, withActionDuration(data)),
    loading: (message: Parameters<ToastFn['loading']>[0], data?: ExternalToast) =>
      sonnerToast.loading(message, withActionDuration(data)),
    promise: sonnerToast.promise,
    dismiss: sonnerToast.dismiss,
    getHistory: sonnerToast.getHistory,
    getToasts: sonnerToast.getToasts,
  },
);

export { useSonner } from 'sonner';
export type { Action, ExternalToast, ToastClassnames, ToastT, ToasterProps } from 'sonner';
