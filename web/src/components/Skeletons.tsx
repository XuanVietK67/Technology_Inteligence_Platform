import { Skeleton } from "@/design-system/core/ui/skeleton/skeleton";

const TABLE_SKELETON_ROWS = [1, 2, 3, 4, 5, 6];
const DETAIL_SKELETON_ROWS = [1, 2, 3];

export interface TableSkeletonProps {
  label: string;
}

export function TableSkeleton({ label }: TableSkeletonProps) {
  return (
    <div role="status" aria-busy="true" aria-label={label} className="space-y-4">
      <div className="rounded-lg border border-border bg-surface-raised p-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div className="space-y-1.5">
            <Skeleton className="h-4 w-20" />
            <Skeleton className="h-control-md w-full" />
          </div>
          <div className="space-y-1.5">
            <Skeleton className="h-4 w-20" />
            <Skeleton className="h-control-md w-full" />
          </div>
          <div className="space-y-1.5">
            <Skeleton className="h-4 w-20" />
            <Skeleton className="h-control-md w-full" />
          </div>
        </div>
      </div>

      <Skeleton className="h-4 w-24" />

      <div className="overflow-hidden rounded-md border border-border bg-surface-raised">
        <div className="flex items-center gap-4 border-b border-border bg-surface-muted px-3 py-2.5">
          <Skeleton className="h-3.5 w-32" />
          <Skeleton className="hidden h-3.5 w-20 sm:block" />
          <Skeleton className="hidden h-3.5 w-24 md:block" />
          <Skeleton className="ml-auto h-3.5 w-20" />
        </div>
        <div className="divide-y divide-border">
          {TABLE_SKELETON_ROWS.map((row) => (
            <div key={row} className="flex h-row items-center gap-4 px-3">
              <Skeleton className="h-4 w-56" />
              <Skeleton className="hidden h-5 w-16 sm:block" />
              <Skeleton className="hidden h-5 w-24 md:block" />
              <Skeleton className="ml-auto h-4 w-20" />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export function DetailSkeleton() {
  return (
    <div
      role="status"
      aria-busy="true"
      aria-label="Loading document"
      className="space-y-6"
    >
      <div className="space-y-3 rounded-lg border border-border bg-surface-raised p-5">
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-5/6" />
        <div className="flex flex-wrap gap-2 pt-1">
          <Skeleton className="h-4 w-24" />
          <Skeleton className="h-5 w-16" />
          <Skeleton className="h-5 w-20" />
        </div>
      </div>

      <div className="space-y-3 rounded-lg border border-border bg-surface-raised p-5">
        <Skeleton className="h-5 w-24" />
        <div className="divide-y divide-border">
          {DETAIL_SKELETON_ROWS.map((row) => (
            <div key={row} className="space-y-2 py-3 first:pt-0 last:pb-0">
              <Skeleton className="h-4 w-32" />
              <Skeleton className="h-3.5 w-48" />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
