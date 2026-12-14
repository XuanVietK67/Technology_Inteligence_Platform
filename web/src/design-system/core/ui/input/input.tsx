import type { ComponentProps } from 'react';
import { cn } from '../../lib/utils';
import { inputVariants, type InputVariantProps } from './input-variants';

export interface InputProps
  extends Omit<ComponentProps<'input'>, 'size'>,
    InputVariantProps {}

export function Input({ className, size = 'md', type = 'text', ...props }: InputProps) {
  return (
    <input
      type={type}
      className={cn(inputVariants({ size }), className)}
      {...props}
    />
  );
}
