import { cva, type VariantProps } from 'class-variance-authority';

export const buttonVariants = cva(
  [
    'inline-flex max-w-full cursor-pointer items-center justify-center gap-2 rounded-md font-medium',
    'whitespace-normal text-center leading-snug',
    'transition-colors duration-(--ds-duration-fast) ease-standard',
    'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
    'disabled:cursor-not-allowed disabled:opacity-50',
    '[&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0',
  ].join(' '),
  {
    variants: {
      variant: {
        primary: 'bg-action-primary text-action-primary-text hover:bg-action-primary-hover',
        secondary: 'bg-action-secondary text-action-secondary-text hover:bg-action-secondary-hover',
        outline: 'border border-border-strong bg-surface-raised text-text hover:bg-surface-hover',
        ghost: 'bg-transparent text-text hover:bg-surface-hover',
        danger: 'bg-action-danger text-action-danger-text hover:bg-action-danger-hover',
      },
      size: {
        sm: 'min-h-control-sm px-2.5 py-1 text-xs',
        md: 'min-h-control-md px-control-x py-1.5 text-sm',
        lg: 'min-h-control-lg px-4 py-2 text-sm',
      },
    },
    defaultVariants: {
      variant: 'primary',
      size: 'md',
    },
  },
);

export type ButtonVariantProps = VariantProps<typeof buttonVariants>;
