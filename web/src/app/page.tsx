import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { ApiStatus } from "@/components/ApiStatus";
import { fetchApiHealth } from "@/lib/api/health";

async function LiveApiStatus() {
  await connection();
  const status = await fetchApiHealth();
  return <ApiStatus status={status} />;
}

export default function HomePage() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-4 p-8">
      <h1 className="text-3xl font-semibold tracking-tight">
        Technology Intelligence Platform
      </h1>
      <Suspense fallback={null}>
        <LiveApiStatus />
      </Suspense>
      <div className="flex items-center gap-4">
        <Link
          href="/documents"
          className="text-sm font-medium underline-offset-4 hover:underline"
        >
          Browse documents
        </Link>
        <Link
          href="/trending"
          className="text-sm font-medium underline-offset-4 hover:underline"
        >
          View trending
        </Link>
      </div>
    </main>
  );
}
