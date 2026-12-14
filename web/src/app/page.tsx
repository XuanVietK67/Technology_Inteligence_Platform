import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { ApiStatus } from "@/components/ApiStatus";
import { AppFrame } from "@/components/AppFrame";
import { Button } from "@/design-system/core/ui/button/button";
import { Skeleton } from "@/design-system/core/ui/skeleton/skeleton";
import { fetchApiHealth } from "@/lib/api/health";

async function LiveApiStatus() {
  await connection();
  const status = await fetchApiHealth();
  return <ApiStatus status={status} />;
}

export default function HomePage() {
  return (
    <AppFrame active="home" title="Technology Intelligence Platform">
      <section className="flex flex-col gap-5 rounded-lg border border-border bg-surface-raised p-6">
        <div className="flex flex-wrap items-center gap-3">
          <Suspense
            fallback={
              <span
                role="status"
                aria-busy="true"
                aria-label="Loading API status"
                className="inline-flex"
              >
                <Skeleton className="h-5 w-16 rounded-sm" />
              </span>
            }
          >
            <LiveApiStatus />
          </Suspense>
        </div>

        <p className="max-w-2xl text-sm text-text-muted">
          Track repositories, research papers, models, and engineering articles
          across sources.
        </p>

        <div className="flex flex-wrap items-center gap-3">
          <Button variant="primary" asChild>
            <Link href="/documents">Browse documents</Link>
          </Button>
          <Button variant="secondary" asChild>
            <Link href="/trending">View trending</Link>
          </Button>
        </div>
      </section>
    </AppFrame>
  );
}
