'use client';

import { Fragment, useCallback, useEffect, useId, useMemo, useRef, useState, type ReactNode } from 'react';
import {
  ChevronRight,
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  User,
} from 'lucide-react';
import { messages } from '../../../../core/i18n/locale';
import { cn } from '../../../../core/lib/utils';
import { Avatar } from '../../../../core/ui/avatar/avatar';
import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
  CommandSeparator,
  CommandShortcut,
} from '../../../../core/ui/command/command';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '../../../../core/ui/dropdown-menu/dropdown-menu';
import { IconButton } from '../../../../core/ui/icon-button/icon-button';
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from '../../../../core/ui/sheet/sheet';
import { Tooltip, TooltipContent, TooltipTrigger } from '../../../../core/ui/tooltip/tooltip';

export interface AppShellNavItem {
  id: string;
  label: string;
  href: string;
  icon: ReactNode;
}

export interface AppShellBreadcrumb {
  label: string;
  href?: string;
}

export interface AppShellCommandItem {
  id: string;
  label: string;
  icon?: ReactNode;
  shortcut?: string;
  keywords?: string[];
  onSelect: () => void;
}

export interface AppShellCommandGroup {
  heading: string;
  items: AppShellCommandItem[];
}

export interface AppShellUser {
  name: string;
  role?: string;
}

export interface AppShellProps {
  brandName: string;
  navItems: AppShellNavItem[];
  activeNavId: string;
  breadcrumbs: AppShellBreadcrumb[];
  commandGroups: AppShellCommandGroup[];
  user?: AppShellUser;
  onProfile?: () => void;
  onSignOut?: () => void;
  title: string;
  subtitle?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
}

function detectMacPlatform(): boolean {
  if (typeof navigator === 'undefined') return false;
  return /Mac|iPhone|iPad|iPod/i.test(navigator.platform || navigator.userAgent);
}

export function AppShell({
  brandName,
  navItems,
  activeNavId,
  breadcrumbs,
  commandGroups,
  user,
  onProfile,
  onSignOut,
  title,
  subtitle,
  actions,
  children,
}: AppShellProps) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);
  const returnFocusRef = useRef<HTMLElement | null>(null);
  const navId = useId();

  const shortcutHint = useMemo(() => (detectMacPlatform() ? '⌘K' : 'Ctrl K'), []);

  const openCommand = useCallback((triggerEl?: HTMLElement | null) => {
    const active = document.activeElement;
    returnFocusRef.current =
      triggerEl ?? (active instanceof HTMLElement ? active : null);
    setCommandOpen(true);
  }, []);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        if (commandOpen) {
          setCommandOpen(false);
        } else {
          openCommand();
        }
      }
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [commandOpen, openCommand]);

  const collapseLabel = collapsed
    ? messages.appShell.expandSidebar
    : messages.appShell.collapseSidebar;

  return (
    <div className="flex min-h-screen bg-surface text-text">
      <aside
        aria-label={messages.appShell.sidebar}
        className={cn(
          'sticky top-0 hidden h-screen shrink-0 flex-col border-r border-border bg-surface-raised md:flex',
          collapsed ? 'w-14' : 'w-sidebar',
        )}
      >
        <div
          className={cn(
            'flex h-header shrink-0 items-center border-b border-border px-2.5',
            collapsed ? 'justify-center' : 'justify-between gap-2',
          )}
        >
          {!collapsed && (
            <span className="truncate px-1.5 text-sm font-semibold text-text">
              {brandName}
            </span>
          )}
          <Tooltip>
            <TooltipTrigger asChild>
              <IconButton
                size="sm"
                variant="ghost"
                aria-label={collapseLabel}
                aria-expanded={!collapsed}
                aria-controls={navId}
                onClick={() => setCollapsed((prev) => !prev)}
              >
                {collapsed ? (
                  <PanelLeftOpen aria-hidden="true" className="size-4" />
                ) : (
                  <PanelLeftClose aria-hidden="true" className="size-4" />
                )}
              </IconButton>
            </TooltipTrigger>
            <TooltipContent side="right">{collapseLabel}</TooltipContent>
          </Tooltip>
        </div>

        <nav
          id={navId}
          aria-label={messages.appShell.mainNav}
          className="flex-1 overflow-y-auto p-2"
        >
          <ul className="space-y-1">
            {navItems.map((item) => {
              const isCurrent = item.id === activeNavId;
              const link = (
                <a
                  href={item.href}
                  aria-current={isCurrent ? 'page' : undefined}
                  className={cn(
                    'flex min-h-control-sm items-center rounded-md text-sm transition-colors duration-(--ds-duration-fast) ease-standard',
                    'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
                    collapsed ? 'justify-center px-2' : 'gap-2.5 px-2.5',
                    isCurrent
                      ? 'bg-surface-selected font-medium text-text'
                      : 'text-text-muted hover:bg-surface-hover hover:text-text',
                  )}
                >
                  <span aria-hidden="true" className="flex size-4 shrink-0 items-center justify-center">
                    {item.icon}
                  </span>
                  <span className={collapsed ? 'sr-only' : 'truncate'}>{item.label}</span>
                </a>
              );

              return (
                <li key={item.id}>
                  {collapsed ? (
                    <Tooltip>
                      <TooltipTrigger asChild>{link}</TooltipTrigger>
                      <TooltipContent side="right">{item.label}</TooltipContent>
                    </Tooltip>
                  ) : (
                    link
                  )}
                </li>
              );
            })}
          </ul>
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-header shrink-0 items-center justify-between gap-2 border-b border-border bg-surface-raised px-3 md:px-6">
          <div className="flex min-w-0 items-center gap-2">
            <Sheet open={mobileNavOpen} onOpenChange={setMobileNavOpen}>
              <Tooltip>
                <TooltipTrigger asChild>
                  <SheetTrigger asChild>
                    <IconButton
                      size="sm"
                      variant="ghost"
                      aria-label={messages.appShell.openNav}
                      className="md:hidden"
                    >
                      <Menu aria-hidden="true" className="size-4" />
                    </IconButton>
                  </SheetTrigger>
                </TooltipTrigger>
                <TooltipContent side="bottom">{messages.appShell.openNav}</TooltipContent>
              </Tooltip>

              <SheetContent side="left" className="w-72 p-0">
                <SheetHeader className="border-b border-border px-4 py-3">
                  <SheetTitle>{messages.appShell.navTitle}</SheetTitle>
                  <SheetDescription className="sr-only">
                    {messages.appShell.navDescription(brandName)}
                  </SheetDescription>
                </SheetHeader>
                <nav aria-label={messages.appShell.mainNav} className="flex-1 overflow-y-auto p-3">
                  <p className="mb-2 px-2.5 text-xs font-semibold text-text-muted">
                    {brandName}
                  </p>
                  <ul className="space-y-1">
                    {navItems.map((item) => {
                      const isCurrent = item.id === activeNavId;
                      return (
                        <li key={item.id}>
                          <a
                            href={item.href}
                            aria-current={isCurrent ? 'page' : undefined}
                            onClick={() => setMobileNavOpen(false)}
                            className={cn(
                              'flex min-h-control-md items-center gap-2.5 rounded-md px-2.5 text-sm transition-colors duration-(--ds-duration-fast) ease-standard',
                              'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
                              isCurrent
                                ? 'bg-surface-selected font-medium text-text'
                                : 'text-text-muted hover:bg-surface-hover hover:text-text',
                            )}
                          >
                            <span
                              aria-hidden="true"
                              className="flex size-4 shrink-0 items-center justify-center"
                            >
                              {item.icon}
                            </span>
                            <span className="truncate">{item.label}</span>
                          </a>
                        </li>
                      );
                    })}
                  </ul>
                </nav>
              </SheetContent>
            </Sheet>

            <nav aria-label={messages.appShell.breadcrumb} className="min-w-0">
              <ol className="flex min-w-0 items-center gap-1.5 text-sm">
                {breadcrumbs.map((crumb, index) => {
                  const isLast = index === breadcrumbs.length - 1;
                  return (
                    <li
                      key={`${crumb.label}-${index}`}
                      className="flex min-w-0 items-center gap-1.5"
                    >
                      {index > 0 && (
                        <ChevronRight
                          aria-hidden="true"
                          className="size-3.5 shrink-0 text-text-muted"
                        />
                      )}
                      {isLast || !crumb.href ? (
                        <span
                          aria-current={isLast ? 'page' : undefined}
                          className="truncate font-medium text-text"
                        >
                          {crumb.label}
                        </span>
                      ) : (
                        <a
                          href={crumb.href}
                          className="truncate rounded-sm text-text-muted transition-colors duration-(--ds-duration-fast) ease-standard hover:text-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring"
                        >
                          {crumb.label}
                        </a>
                      )}
                    </li>
                  );
                })}
              </ol>
            </nav>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              aria-keyshortcuts="Control+K Meta+K"
              onClick={(event) => openCommand(event.currentTarget)}
              className={cn(
                'hidden h-control-sm cursor-pointer items-center gap-2 rounded-md border border-border bg-surface px-2.5 text-sm text-text-muted md:inline-flex',
                'transition-colors duration-(--ds-duration-fast) ease-standard hover:bg-surface-hover hover:text-text',
                'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
              )}
            >
              <Search aria-hidden="true" className="size-4 shrink-0" />
              <span>{messages.appShell.search}</span>
              <kbd
                aria-hidden="true"
                className="ml-2 rounded-sm border border-border bg-surface-raised px-1.5 py-0.5 font-mono text-xs text-text-muted"
              >
                {shortcutHint}
              </kbd>
            </button>

            <Tooltip>
              <TooltipTrigger asChild>
                <IconButton
                  size="sm"
                  variant="ghost"
                  aria-label={messages.appShell.search}
                  aria-keyshortcuts="Control+K Meta+K"
                  onClick={(event) => openCommand(event.currentTarget)}
                  className="md:hidden"
                >
                  <Search aria-hidden="true" className="size-4" />
                </IconButton>
              </TooltipTrigger>
              <TooltipContent side="bottom" shortcut={shortcutHint}>
                {messages.appShell.search}
              </TooltipContent>
            </Tooltip>

            {user && (
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <button
                    type="button"
                    className={cn(
                      'inline-flex min-h-control-sm min-w-control-sm cursor-pointer items-center justify-center rounded-full p-0.5',
                      'transition-colors duration-(--ds-duration-fast) ease-standard hover:bg-surface-hover',
                      'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring',
                    )}
                  >
                    <Avatar name={user.name} size="sm" aria-hidden="true" />
                    <span className="sr-only">{messages.appShell.account}</span>
                  </button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuLabel>
                    <div className="text-sm font-medium text-text">{user.name}</div>
                    {user.role && <div className="text-xs font-normal text-text-muted">{user.role}</div>}
                  </DropdownMenuLabel>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onSelect={() => onProfile?.()}>
                    <User aria-hidden="true" />
                    {messages.appShell.profile}
                  </DropdownMenuItem>
                  <DropdownMenuItem onSelect={() => onSignOut?.()}>
                    <LogOut aria-hidden="true" />
                    {messages.appShell.signOut}
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            )}
          </div>
        </header>

        <main className="mx-auto w-full max-w-content min-w-0 flex-1 px-4 py-5 md:px-6">
          <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
            <div className="flex min-w-0 flex-wrap items-baseline gap-2.5">
              <h1 className="text-xl font-semibold text-text md:text-2xl">{title}</h1>
              {subtitle}
            </div>
            {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
          </div>
          {children}
        </main>
      </div>

      <CommandDialog
        open={commandOpen}
        onOpenChange={setCommandOpen}
        title={messages.appShell.commandTitle}
        description={messages.appShell.commandDescription}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          const target = returnFocusRef.current;
          returnFocusRef.current = null;
          if (target && document.contains(target)) {
            target.focus();
          }
        }}
      >
        <CommandInput placeholder={messages.appShell.commandPlaceholder} />
        <CommandList>
          <CommandEmpty>{messages.appShell.commandEmpty}</CommandEmpty>
          {commandGroups.map((group, groupIndex) => (
            <Fragment key={group.heading}>
              {groupIndex > 0 && <CommandSeparator />}
              <CommandGroup heading={group.heading}>
                {group.items.map((item) => (
                  <CommandItem
                    key={item.id}
                    value={item.label}
                    keywords={item.keywords}
                    onSelect={() => {
                      setCommandOpen(false);
                      item.onSelect();
                    }}
                  >
                    {item.icon}
                    <span>{item.label}</span>
                    {item.shortcut && <CommandShortcut>{item.shortcut}</CommandShortcut>}
                  </CommandItem>
                ))}
              </CommandGroup>
            </Fragment>
          ))}
        </CommandList>
      </CommandDialog>
    </div>
  );
}
