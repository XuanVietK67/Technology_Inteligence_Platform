import Link from "next/link";
import { DOCUMENT_SOURCES, type DocumentQuery } from "@/lib/api/documents";

export interface DocumentFiltersProps {
  query: DocumentQuery;
}

const inputClassName =
  "rounded-md border border-neutral-300 bg-transparent px-3 py-1.5 text-sm shadow-xs focus:border-neutral-500 focus:outline-none dark:border-neutral-700 dark:focus:border-neutral-400";

const labelClassName =
  "text-xs font-medium text-neutral-700 dark:text-neutral-300";

export function DocumentFilters({ query }: DocumentFiltersProps) {
  const formKey = [
    query.q ?? "",
    query.source ?? "",
    query.topic ?? "",
    query.published_from ?? "",
    query.published_to ?? "",
  ].join("\0");

  return (
    <form
      key={formKey}
      method="get"
      action="/documents"
      className="flex flex-col gap-4 rounded-lg border border-neutral-200 p-4 dark:border-neutral-800"
    >
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div className="flex flex-col gap-1">
          <label htmlFor="documents-q" className={labelClassName}>
            Search
          </label>
          <input
            id="documents-q"
            name="q"
            type="search"
            defaultValue={query.q ?? ""}
            className={inputClassName}
          />
        </div>

        <div className="flex flex-col gap-1">
          <label htmlFor="documents-source" className={labelClassName}>
            Source
          </label>
          <select
            id="documents-source"
            name="source"
            defaultValue={query.source ?? ""}
            className={inputClassName}
          >
            <option value="">All sources</option>
            {DOCUMENT_SOURCES.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-col gap-1">
          <label htmlFor="documents-topic" className={labelClassName}>
            Topic
          </label>
          <input
            id="documents-topic"
            name="topic"
            type="text"
            defaultValue={query.topic ?? ""}
            className={inputClassName}
          />
        </div>

        <div className="flex flex-col gap-1">
          <label htmlFor="documents-published-from" className={labelClassName}>
            Published from
          </label>
          <input
            id="documents-published-from"
            name="published_from"
            type="date"
            defaultValue={query.published_from ?? ""}
            className={inputClassName}
          />
        </div>

        <div className="flex flex-col gap-1">
          <label htmlFor="documents-published-to" className={labelClassName}>
            Published to
          </label>
          <input
            id="documents-published-to"
            name="published_to"
            type="date"
            defaultValue={query.published_to ?? ""}
            className={inputClassName}
          />
        </div>
      </div>

      <div className="flex items-center gap-3">
        <button
          type="submit"
          className="rounded-md bg-neutral-900 px-4 py-1.5 text-sm font-medium text-white hover:bg-neutral-700 dark:bg-neutral-100 dark:text-neutral-900 dark:hover:bg-neutral-300"
        >
          Search
        </button>
        <Link
          href="/documents"
          className="text-sm font-medium text-neutral-600 underline-offset-4 hover:underline dark:text-neutral-400"
        >
          Clear filters
        </Link>
      </div>
    </form>
  );
}
