import Link from "next/link";
import {
  TRENDING_SOURCES,
  TRENDING_WINDOWS,
  type TrendingQuery,
} from "@/lib/api/trending";

export interface TrendingFiltersProps {
  query: TrendingQuery;
}

const inputClassName =
  "rounded-md border border-neutral-300 bg-transparent px-3 py-1.5 text-sm shadow-xs focus:border-neutral-500 focus:outline-none dark:border-neutral-700 dark:focus:border-neutral-400";

const labelClassName =
  "text-xs font-medium text-neutral-700 dark:text-neutral-300";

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
      className="flex flex-col gap-4 rounded-lg border border-neutral-200 p-4 dark:border-neutral-800"
    >
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="flex flex-col gap-1">
          <label htmlFor="trending-window" className={labelClassName}>
            Window
          </label>
          <select
            id="trending-window"
            name="window"
            defaultValue={query.window ?? "24h"}
            className={inputClassName}
          >
            {TRENDING_WINDOWS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-col gap-1">
          <label htmlFor="trending-source" className={labelClassName}>
            Source
          </label>
          <select
            id="trending-source"
            name="source"
            defaultValue={query.source ?? ""}
            className={inputClassName}
          >
            <option value="">All sources</option>
            {TRENDING_SOURCES.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-col gap-1">
          <label htmlFor="trending-topic" className={labelClassName}>
            Topic
          </label>
          <input
            id="trending-topic"
            name="topic"
            type="text"
            defaultValue={query.topic ?? ""}
            className={inputClassName}
          />
        </div>
      </div>

      <div className="flex items-center gap-3">
        <button
          type="submit"
          className="rounded-md bg-neutral-900 px-4 py-1.5 text-sm font-medium text-white hover:bg-neutral-700 dark:bg-neutral-100 dark:text-neutral-900 dark:hover:bg-neutral-300"
        >
          Apply
        </button>
        <Link
          href="/trending"
          className="text-sm font-medium text-neutral-600 underline-offset-4 hover:underline dark:text-neutral-400"
        >
          Clear filters
        </Link>
      </div>
    </form>
  );
}
