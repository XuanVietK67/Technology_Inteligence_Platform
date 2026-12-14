import { cva, type VariantProps } from 'class-variance-authority';

export const badgeVariants = cva(
  'inline-flex items-center gap-1 rounded-sm border px-2 py-0.5 text-xs font-medium leading-tight whitespace-nowrap [&_svg]:size-3 [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        neutral: 'border-border bg-surface-muted text-text',
        success: 'border-transparent bg-status-success-surface text-status-success',
        warning: 'border-transparent bg-status-warning-surface text-status-warning',
        danger: 'border-transparent bg-status-danger-surface text-status-danger',
        info: 'border-transparent bg-status-info-surface text-status-info',
      },
    },
    defaultVariants: {
      variant: 'neutral',
    },
  },
);

export type BadgeVariantProps = VariantProps<typeof badgeVariants>;
