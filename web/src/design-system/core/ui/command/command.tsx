'use client';

import type { ComponentProps } from 'react';
import { Command as CommandPrimitive, useCommandState } from 'cmdk';
import { Search } from 'lucide-react';
import { messages } from '../../i18n/locale';
import { cn } from '../../lib/utils';
import { viFilter } from '../../lib/vi';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from '../dialog/dialog';

export type CommandProps = ComponentProps<typeof CommandPrimitive>;

export function Command({
  className,
  filter = viFilter,
  label = messages.command.label,
  ...props
}: CommandProps) {
  return (
    <CommandPrimitive
      filter={filter}
      label={label}
      className={cn(
        'flex h-full w-full flex-col overflow-hidden rounded-lg bg-surface-raised text-text',
        className,
      )}
      {...props}
    />
  );
}

export interface CommandDialogProps extends ComponentProps<typeof Dialog> {
  title?: string;
  description?: string;
  className?: string;
  showCloseButton?: boolean;
  onCloseAutoFocus?: ComponentProps<typeof DialogContent>['onCloseAutoFocus'];
}

export function CommandDialog({
  title = messages.command.title,
  description = messages.command.description,
  className,
  showCloseButton = true,
  onCloseAutoFocus,
  children,
  ...props
}: CommandDialogProps) {
  return (
    <Dialog {...props}>
      <DialogContent
        size="md"
        showCloseButton={showCloseButton}
        onCloseAutoFocus={onCloseAutoFocus}
        className={cn('gap-0 overflow-hidden p-0', className)}
      >
        <DialogTitle className="sr-only">{title}</DialogTitle>
        <DialogDescription className="sr-only">{description}</DialogDescription>
        <Command
          label={title}
          className={cn(
            'rounded-none border-0',
            showCloseButton && '[&_[data-slot=command-input-wrapper]]:pr-11',
          )}
        >
          {children}
        </Command>
      </DialogContent>
    </Dialog>
  );
}

export type CommandInputProps = ComponentProps<typeof CommandPrimitive.Input>;

export function CommandInput({ className, ...props }: CommandInputProps) {
  return (
    <div
      data-slot="command-input-wrapper"
      className="flex items-center gap-2 border-b border-border px-3 py-2"
    >
      <Search aria-hidden="true" className="size-4 shrink-0 text-text-muted" />
      <CommandPrimitive.Input
        className={cn(
          'flex h-control-sm w-full rounded-sm bg-transparent text-sm text-text',
          'placeholder:text-text-muted',
          'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
          'disabled:cursor-not-allowed disabled:opacity-50',
          className,
        )}
        {...props}
      />
    </div>
  );
}

export type CommandListProps = ComponentProps<typeof CommandPrimitive.List>;

export function CommandList({
  className,
  label = messages.command.listLabel,
  ...props
}: CommandListProps) {
  return (
    <CommandPrimitive.List
      label={label}
      className={cn('max-h-72 overflow-x-hidden overflow-y-auto p-1', className)}
      {...props}
    />
  );
}

export type CommandEmptyProps = ComponentProps<typeof CommandPrimitive.Empty>;

export function CommandEmpty({ className, ...props }: CommandEmptyProps) {
  return (
    <CommandPrimitive.Empty
      className={cn('py-6 text-center text-sm text-text-muted', className)}
      {...props}
    />
  );
}

export type CommandGroupProps = ComponentProps<typeof CommandPrimitive.Group>;

export function CommandGroup({ className, ...props }: CommandGroupProps) {
  return (
    <CommandPrimitive.Group
      className={cn(
        'overflow-hidden p-1 text-text',
        '[&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-xs [&_[cmdk-group-heading]]:font-medium [&_[cmdk-group-heading]]:text-text-muted',
        className,
      )}
      {...props}
    />
  );
}

export interface CommandSeparatorProps extends ComponentProps<'div'> {
  alwaysRender?: boolean;
}

export function CommandSeparator({
  className,
  alwaysRender = false,
  ...props
}: CommandSeparatorProps) {
  const isEmptySearch = useCommandState((state) => !state.search);
  if (!alwaysRender && !isEmptySearch) return null;
  return (
    <div
      data-slot="command-separator"
      aria-hidden="true"
      className={cn('-mx-1 my-1 h-px bg-border', className)}
      {...props}
    />
  );
}

export type CommandItemProps = ComponentProps<typeof CommandPrimitive.Item>;

export function CommandItem({ className, ...props }: CommandItemProps) {
  return (
    <CommandPrimitive.Item
      className={cn(
        'relative flex min-h-control-sm cursor-pointer items-center gap-2 rounded-sm px-2 py-1.5 text-sm text-text select-none',
        'transition-colors duration-(--ds-duration-fast) ease-standard',
        'data-[selected=true]:bg-surface-hover data-[selected=true]:text-text data-[selected=true]:outline-2 data-[selected=true]:-outline-offset-2 data-[selected=true]:outline-focus-ring',
        'data-[disabled=true]:pointer-events-none data-[disabled=true]:opacity-50',
        '[&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0 [&_svg]:text-text-muted',
        className,
      )}
      {...props}
    />
  );
}

export type CommandShortcutProps = ComponentProps<'span'>;

export function CommandShortcut({ className, ...props }: CommandShortcutProps) {
  return (
    <span
      className={cn('ml-auto font-mono text-xs tracking-wide text-text-muted', className)}
      {...props}
    />
  );
}
