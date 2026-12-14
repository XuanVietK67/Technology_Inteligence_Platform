import { cva, type VariantProps } from 'class-variance-authority';

export const selectTriggerVariants = cva(
  [
    'flex w-full min-w-0 cursor-pointer items-center justify-between gap-2 rounded-md border border-border-strong bg-surface-raised text-left text-text',
    'transition-colors duration-(--ds-duration-fast) ease-standard',
    'hover:bg-surface-hover',
    'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
    'disabled:cursor-not-allowed disabled:opacity-50',
    'aria-invalid:border-status-danger',
    'data-[placeholder]:text-text-muted',
    '[&>span]:line-clamp-1',
  ].join(' '),
  {
    variants: {
      size: {
        sm: 'h-control-sm px-2.5 text-xs',
        md: 'h-control-md px-control-x text-sm',
      },
    },
    defaultVariants: {
      size: 'md',
    },
  },
);

export type SelectTriggerVariantProps = VariantProps<typeof selectTriggerVariants>;
