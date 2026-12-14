'use client';

import { useId, useState } from 'react';
import { Check, ChevronsUpDown } from 'lucide-react';
import { Popover as PopoverPrimitive } from 'radix-ui';
import { messages } from '../../i18n/locale';
import { cn } from '../../lib/utils';
import { viFilter } from '../../lib/vi';
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from '../command/command';
import {
  comboboxTriggerVariants,
  type ComboboxTriggerVariantProps,
} from './combobox-variants';

export interface ComboboxOption {
  value: string;
  label: string;
  disabled?: boolean;
  keywords?: string[];
}

export interface ComboboxProps extends ComboboxTriggerVariantProps {
  options: ComboboxOption[];
  value?: string;
  onValueChange?: (value: string) => void;
  placeholder?: string;
  searchPlaceholder?: string;
  emptyText?: string;
  disabled?: boolean;
  id?: string;
  required?: boolean;
  className?: string;
  'aria-invalid'?: boolean | 'true' | 'false';
  'aria-describedby'?: string;
  'aria-labelledby'?: string;
  'aria-label'?: string;
}

export function Combobox({
  options,
  value,
  onValueChange,
  placeholder = messages.combobox.placeholder,
  searchPlaceholder = messages.combobox.searchPlaceholder,
  emptyText = messages.combobox.empty,
  disabled = false,
  size = 'md',
  id,
  required,
  className,
  'aria-invalid': ariaInvalid,
  'aria-describedby': ariaDescribedBy,
  'aria-labelledby': ariaLabelledBy,
  'aria-label': ariaLabel,
}: ComboboxProps) {
  const [open, setOpen] = useState(false);
  const contentId = useId();
  const selected = options.find((option) => option.value === value);

  return (
    <PopoverPrimitive.Root open={open} onOpenChange={setOpen}>
      <PopoverPrimitive.Trigger asChild>
        <button
          type="button"
          id={id}
          role="combobox"
          aria-expanded={open}
          aria-controls={open ? contentId : undefined}
          aria-required={required || undefined}
          aria-invalid={ariaInvalid}
          aria-describedby={ariaDescribedBy}
          aria-labelledby={ariaLabelledBy}
          aria-label={ariaLabel}
          disabled={disabled}
          className={cn(comboboxTriggerVariants({ size }), className)}
        >
          <span
            title={selected ? selected.label : placeholder}
            className={cn('truncate', !selected && 'text-text-muted')}
          >
            {selected ? selected.label : placeholder}
          </span>
          <ChevronsUpDown aria-hidden="true" className="size-4 shrink-0 text-text-muted" />
        </button>
      </PopoverPrimitive.Trigger>
      <PopoverPrimitive.Portal>
        <PopoverPrimitive.Content
          id={contentId}
          align="start"
          sideOffset={4}
          aria-label={searchPlaceholder}
          className="z-50 w-(--radix-popover-trigger-width) overflow-hidden rounded-lg border border-border bg-surface-raised p-0 text-text shadow-md"
        >
          <Command
            label={searchPlaceholder}
            defaultValue={selected?.value}
            filter={(_itemValue, search, keywords) => viFilter('', search, keywords)}
          >
            <CommandInput placeholder={searchPlaceholder} />
            <CommandList label={searchPlaceholder}>
              <CommandEmpty>{emptyText}</CommandEmpty>
              <CommandGroup>
                {options.map((option) => (
                  <CommandItem
                    key={option.value}
                    value={option.value}
                    keywords={[option.label, ...(option.keywords ?? [])]}
                    disabled={option.disabled}
                    onSelect={() => {
                      onValueChange?.(option.value);
                      setOpen(false);
                    }}
                  >
                    <Check
                      aria-hidden="true"
                      className={cn(
                        'size-4 shrink-0 text-text',
                        value === option.value ? 'opacity-100' : 'opacity-0',
                      )}
                    />
                    <span title={option.label} className="truncate">
                      {option.label}
                    </span>
                  </CommandItem>
                ))}
              </CommandGroup>
            </CommandList>
          </Command>
        </PopoverPrimitive.Content>
      </PopoverPrimitive.Portal>
    </PopoverPrimitive.Root>
  );
}
