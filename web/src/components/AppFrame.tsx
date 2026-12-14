"use client";

import { useMemo, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { FileText, Home, TrendingUp } from "lucide-react";
import {
  AppShell,
  type AppShellBreadcrumb,
  type AppShellCommandGroup,
  type AppShellNavItem,
} from "@/design-system/systems/workspace/patterns/app-shell/app-shell";

export interface AppFrameProps {
  active: "home" | "documents" | "trending";
  title: string;
  subtitle?: ReactNode;
  actions?: ReactNode;
  breadcrumbs?: AppShellBreadcrumb[];
  children: ReactNode;
}

const NAV_ITEMS: AppShellNavItem[] = [
  {
    id: "home",
    label: "Home",
    href: "/",
    icon: <Home aria-hidden="true" className="size-4" />,
  },
  {
    id: "documents",
    label: "Documents",
    href: "/documents",
    icon: <FileText aria-hidden="true" className="size-4" />,
  },
  {
    id: "trending",
    label: "Trending",
    href: "/trending",
    icon: <TrendingUp aria-hidden="true" className="size-4" />,
  },
];

export function AppFrame({
  active,
  title,
  subtitle,
  actions,
  breadcrumbs,
  children,
}: AppFrameProps) {
  const router = useRouter();

  const commandGroups = useMemo<AppShellCommandGroup[]>(
    () => [
      {
        heading: "Go to",
        items: [
          {
            id: "home",
            label: "Home",
            icon: <Home aria-hidden="true" className="size-4" />,
            onSelect: () => router.push("/"),
          },
          {
            id: "documents",
            label: "Documents",
            icon: <FileText aria-hidden="true" className="size-4" />,
            onSelect: () => router.push("/documents"),
          },
          {
            id: "trending",
            label: "Trending",
            icon: <TrendingUp aria-hidden="true" className="size-4" />,
            onSelect: () => router.push("/trending"),
          },
        ],
      },
    ],
    [router],
  );

  return (
    <AppShell
      brandName="Techintel"
      navItems={NAV_ITEMS}
      activeNavId={active}
      breadcrumbs={breadcrumbs ?? [{ label: title }]}
      commandGroups={commandGroups}
      title={title}
      subtitle={subtitle}
      actions={actions}
    >
      {children}
    </AppShell>
  );
}
