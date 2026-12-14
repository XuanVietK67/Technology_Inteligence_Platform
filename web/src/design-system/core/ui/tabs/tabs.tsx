'use client';

import { createContext, useContext, type ComponentProps } from 'react';
import { Tabs as TabsPrimitive } from 'radix-ui';
import { cn } from '../../lib/utils';
import {
  tabsListVariants,
  tabsTriggerVariants,
  type TabsListVariantProps,
  type TabsTriggerVariantProps,
  type TabsVariant,
} from './tabs-variants';

const TabsVariantContext = createContext<TabsVariant>('line');

export type TabsProps = ComponentProps<typeof TabsPrimitive.Root>;

export function Tabs({ className, ...props }: TabsProps) {
  return <TabsPrimitive.Root className={cn('flex flex-col gap-3', className)} {...props} />;
}

export interface TabsListProps
  extends ComponentProps<typeof TabsPrimitive.List>,
    TabsListVariantProps {
  variant?: TabsVariant;
}

export function TabsList({ className, variant = 'line', ...props }: TabsListProps) {
  return (
    <TabsVariantContext.Provider value={variant}>
      <TabsPrimitive.List
        className={cn(tabsListVariants({ variant }), className)}
        {...props}
      />
    </TabsVariantContext.Provider>
  );
}

export interface TabsTriggerProps
  extends ComponentProps<typeof TabsPrimitive.Trigger>,
    TabsTriggerVariantProps {}

export function TabsTrigger({ className, variant, ...props }: TabsTriggerProps) {
  const contextVariant = useContext(TabsVariantContext);
  const resolvedVariant = variant ?? contextVariant;
  return (
    <TabsPrimitive.Trigger
      className={cn(tabsTriggerVariants({ variant: resolvedVariant }), className)}
      {...props}
    />
  );
}

export type TabsContentProps = ComponentProps<typeof TabsPrimitive.Content>;

export function TabsContent({ className, ...props }: TabsContentProps) {
  return (
    <TabsPrimitive.Content
      className={cn(
        'rounded-md text-sm text-text',
        'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
        className,
      )}
      {...props}
    />
  );
}
