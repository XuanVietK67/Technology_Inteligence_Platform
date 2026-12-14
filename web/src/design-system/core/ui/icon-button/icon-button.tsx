import type { ComponentProps } from 'react';
import { cn } from '../../lib/utils';
import { Button } from '../button/button';
import { iconButtonSizeVariants, type IconButtonSizeProps } from './icon-button-variants';

export interface IconButtonProps
  extends Omit<ComponentProps<typeof Button>, 'variant' | 'size' | 'aria-label'>,
    IconButtonSizeProps {
  'aria-label': string;
  variant?: 'ghost' | 'outline' | 'secondary' | 'danger';
}

export function IconButton({
  className,
  variant = 'ghost',
  size = 'md',
  ...props
}: IconButtonProps) {
  return (
    <Button
      variant={variant}
      size={size}
      className={cn(iconButtonSizeVariants({ size }), className)}
      {...props}
    />
  );
}
