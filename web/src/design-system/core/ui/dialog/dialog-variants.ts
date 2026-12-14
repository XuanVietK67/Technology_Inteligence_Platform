import { cva, type VariantProps } from 'class-variance-authority';

export const dialogContentVariants = cva(
  [
    'fixed inset-x-4 top-1/2 z-50 mx-auto grid w-auto max-h-11/12 -translate-y-1/2 gap-4 overflow-y-auto',
    'rounded-lg border border-border bg-surface-raised p-6 text-text shadow-lg',
    'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
  ].join(' '),
  {
    variants: {
      size: {
        sm: 'max-w-sm',
        md: 'max-w-lg',
        lg: 'max-w-2xl',
      },
    },
    defaultVariants: {
      size: 'md',
    },
  },
);

export type DialogContentVariantProps = VariantProps<typeof dialogContentVariants>;
