import type { ComponentProps, ReactNode } from 'react';
import { cn } from '../../lib/utils';
import { badgeVariants, type BadgeVariantProps } from './badge-variants';

export interface BadgeProps extends ComponentProps<'span'>, BadgeVariantProps {
  children: ReactNode;
}

export function Badge({ className, variant = 'neutral', children, ...props }: BadgeProps) {
  return (
    <span className={cn(badgeVariants({ variant }), className)} {...props}>
      {children}
    </span>
  );
}
