import Link from "next/link";
import { Button } from "@/design-system/core/ui/button/button";
import { Input } from "@/design-system/core/ui/input/input";
import { inputVariants } from "@/design-system/core/ui/input/input-variants";
import {
  TRENDING_SOURCES,
  TRENDING_WINDOWS,
  type TrendingQuery,
} from "@/lib/api/trending";

export interface TrendingFiltersProps {
  query: TrendingQuery;
}

const labelClassName = "block text-sm font-medium text-text";
const selectClassName = inputVariants({ size: "md" });

export function TrendingFilters({ query }: TrendingFiltersProps) {
  const formKey = [
    query.window ?? "24h",
    query.source ?? "",
    query.topic ?? "",
  ].join("\0");

  return (
    <form
      key={formKey}
      method="get"
      action="/trending"
      className="flex flex-col gap-4 rounded-lg border border-border bg-surface-raised p-4"
    >
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="space-y-1.5">
          <label htmlFor="trending-window" className={labelClassName}>
            Window
          </label>
          <select
            id="trending-window"
            name="window"
            defaultValue={query.window ?? "24h"}
            className={selectClassName}
          >
            {TRENDING_WINDOWS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1.5">
          <label htmlFor="trending-source" className={labelClassName}>
            Source
          </label>
          <select
            id="trending-source"
            name="source"
            defaultValue={query.source ?? ""}
            className={selectClassName}
          >
            <option value="">All sources</option>
            {TRENDING_SOURCES.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1.5">
          <label htmlFor="trending-topic" className={labelClassName}>
            Topic
          </label>
          <Input
            id="trending-topic"
            name="topic"
            type="text"
            defaultValue={query.topic ?? ""}
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <Button type="submit" variant="primary">
          Apply
        </Button>
        <Button variant="ghost" asChild>
          <Link href="/trending">Clear filters</Link>
        </Button>
      </div>
    </form>
  );
}
