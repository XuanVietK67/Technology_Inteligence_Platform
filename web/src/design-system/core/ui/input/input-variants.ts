import { cva, type VariantProps } from 'class-variance-authority';

export const inputVariants = cva(
  [
    'w-full min-w-0 rounded-md border border-border-strong bg-surface-raised text-text',
    'placeholder:text-text-muted',
    'transition-colors duration-(--ds-duration-fast) ease-standard',
    'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
    'disabled:cursor-not-allowed disabled:opacity-50',
    'read-only:bg-surface-muted',
    'aria-invalid:border-status-danger',
  ].join(' '),
  {
    variants: {
      size: {
        sm: 'h-control-sm px-2.5 text-xs',
        md: 'h-control-md px-control-x text-sm',
        lg: 'h-control-lg px-3.5 text-sm',
      },
    },
    defaultVariants: {
      size: 'md',
    },
  },
);

export type InputVariantProps = VariantProps<typeof inputVariants>;
