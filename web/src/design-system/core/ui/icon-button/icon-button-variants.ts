import { cva, type VariantProps } from 'class-variance-authority';

export const iconButtonSizeVariants = cva('shrink-0 p-0', {
  variants: {
    size: {
      sm: 'size-control-sm',
      md: 'size-control-md',
      lg: 'size-control-lg',
    },
  },
  defaultVariants: {
    size: 'md',
  },
});

export type IconButtonSizeProps = VariantProps<typeof iconButtonSizeVariants>;
