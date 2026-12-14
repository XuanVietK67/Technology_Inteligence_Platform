import type { Messages } from './vi';

export const enMessages: Messages = {
  pagination: {
    label: 'Pagination',
    previous: 'Previous page',
    next: 'Next page',
    page: (n: number) => `Page ${n}`,
  },
  combobox: {
    placeholder: 'Select an item',
    searchPlaceholder: 'Search…',
    empty: 'No results found',
  },
  command: {
    label: 'Command palette',
    title: 'Command palette',
    description: 'Search and run commands quickly with the keyboard.',
    listLabel: 'Command list',
  },
  dialog: {
    close: 'Close',
  },
  sheet: {
    close: 'Close',
  },
  toast: {
    region: 'Notifications',
    close: 'Close notification',
  },
  appShell: {
    sidebar: 'Sidebar',
    expandSidebar: 'Expand sidebar',
    collapseSidebar: 'Collapse sidebar',
    mainNav: 'Main navigation',
    openNav: 'Open navigation menu',
    navTitle: 'Navigation',
    navDescription: (brand: string) => `Move between the main sections of ${brand}.`,
    breadcrumb: 'Breadcrumb',
    search: 'Search or run a command',
    account: 'Account',
    profile: 'Profile',
    signOut: 'Sign out',
    commandTitle: 'Command palette',
    commandDescription: 'Search pages or run actions quickly with the keyboard.',
    commandPlaceholder: 'Type a command or search…',
    commandEmpty: 'No matching commands.',
  },
};
