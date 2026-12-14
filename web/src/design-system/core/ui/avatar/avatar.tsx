'use client';

import type { ComponentProps } from 'react';
import { Avatar as AvatarPrimitive } from 'radix-ui';
import { cn } from '../../lib/utils';
import { getInitials } from '../../lib/vi';
import { avatarVariants, type AvatarVariantProps } from './avatar-variants';

export interface AvatarProps
  extends Omit<ComponentProps<typeof AvatarPrimitive.Root>, 'children'>,
    AvatarVariantProps {
  name: string;
  src?: string;
}

export function Avatar({
  name,
  src,
  size = 'md',
  className,
  'aria-hidden': ariaHidden,
  ...props
}: AvatarProps) {
  const initials = getInitials(name);
  const isHidden = ariaHidden === true || ariaHidden === 'true';

  return (
    <AvatarPrimitive.Root
      role={isHidden ? undefined : 'img'}
      aria-label={isHidden ? undefined : name}
      aria-hidden={ariaHidden}
      title={isHidden ? undefined : name}
      className={cn(avatarVariants({ size }), className)}
      {...props}
    >
      {src && (
        <AvatarPrimitive.Image
          src={src}
          alt=""
          className="aspect-square size-full object-cover"
        />
      )}
      <AvatarPrimitive.Fallback
        aria-hidden="true"
        className="flex size-full items-center justify-center bg-surface-muted text-text"
      >
        {initials}
      </AvatarPrimitive.Fallback>
    </AvatarPrimitive.Root>
  );
}
