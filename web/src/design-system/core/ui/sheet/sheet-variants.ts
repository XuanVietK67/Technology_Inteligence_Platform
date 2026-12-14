import { cva, type VariantProps } from 'class-variance-authority';

export const sheetContentVariants = cva(
  [
    'fixed inset-y-0 z-50 flex w-full max-w-md flex-col gap-4 overflow-y-auto',
    'bg-surface-raised p-6 text-text shadow-lg',
    'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
  ].join(' '),
  {
    variants: {
      side: {
        right: 'right-0 border-l border-border',
        left: 'left-0 border-r border-border',
      },
    },
    defaultVariants: {
      side: 'right',
    },
  },
);

export type SheetContentVariantProps = VariantProps<typeof sheetContentVariants>;
