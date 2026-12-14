import { cva, type VariantProps } from 'class-variance-authority';

export type TabsVariant = 'line' | 'segmented';

export const tabsListVariants = cva('inline-flex max-w-full items-center gap-1 overflow-x-auto', {
  variants: {
    variant: {
      line: 'border-b border-border p-1',
      segmented: 'rounded-md bg-surface-muted p-1',
    },
  },
  defaultVariants: {
    variant: 'line',
  },
});

export const tabsTriggerVariants = cva(
  [
    'relative inline-flex shrink-0 cursor-pointer items-center justify-center whitespace-nowrap text-sm font-medium text-text-muted',
    'transition-colors duration-(--ds-duration-fast) ease-standard',
    'hover:text-text',
    'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
    'disabled:cursor-not-allowed disabled:opacity-50',
  ].join(' '),
  {
    variants: {
      variant: {
        line: [
          'min-h-control-md rounded-sm px-3 py-1.5',
          'data-[state=active]:text-text',
          'data-[state=active]:after:absolute data-[state=active]:after:inset-x-0 data-[state=active]:after:-bottom-1 data-[state=active]:after:h-0.5 data-[state=active]:after:bg-action-primary',
        ].join(' '),
        segmented: [
          'min-h-control-sm rounded-sm border border-transparent px-3 py-1',
          'data-[state=active]:border-border data-[state=active]:bg-surface-raised data-[state=active]:text-text',
        ].join(' '),
      },
    },
    defaultVariants: {
      variant: 'line',
    },
  },
);

export type TabsListVariantProps = VariantProps<typeof tabsListVariants>;
export type TabsTriggerVariantProps = VariantProps<typeof tabsTriggerVariants>;
