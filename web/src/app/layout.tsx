import type { Metadata } from "next";
import { locale } from "@/design-system/core/i18n/locale";
import "../design-system/systems/workspace/fonts";
import "./globals.css";

export const metadata: Metadata = {
  title: "Technology Intelligence Platform",
  description: "Technology Intelligence Platform",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang={locale} className="h-full antialiased">
      <body className="min-h-full">{children}</body>
    </html>
  );
}
