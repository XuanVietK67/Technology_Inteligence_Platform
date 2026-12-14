import Link from "next/link";
import { Button } from "@/design-system/core/ui/button/button";
import { Input } from "@/design-system/core/ui/input/input";
import { inputVariants } from "@/design-system/core/ui/input/input-variants";
import { DOCUMENT_SOURCES, type DocumentQuery } from "@/lib/api/documents";

export interface DocumentFiltersProps {
  query: DocumentQuery;
}

const labelClassName = "block text-sm font-medium text-text";
const selectClassName = inputVariants({ size: "md" });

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
      className="flex flex-col gap-4 rounded-lg border border-border bg-surface-raised p-4"
    >
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div className="space-y-1.5">
          <label htmlFor="documents-q" className={labelClassName}>
            Search
          </label>
          <Input
            id="documents-q"
            name="q"
            type="search"
            defaultValue={query.q ?? ""}
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor="documents-source" className={labelClassName}>
            Source
          </label>
          <select
            id="documents-source"
            name="source"
            defaultValue={query.source ?? ""}
            className={selectClassName}
          >
            <option value="">All sources</option>
            {DOCUMENT_SOURCES.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1.5">
          <label htmlFor="documents-topic" className={labelClassName}>
            Topic
          </label>
          <Input
            id="documents-topic"
            name="topic"
            type="text"
            defaultValue={query.topic ?? ""}
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor="documents-published-from" className={labelClassName}>
            Published from
          </label>
          <Input
            id="documents-published-from"
            name="published_from"
            type="date"
            defaultValue={query.published_from ?? ""}
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor="documents-published-to" className={labelClassName}>
            Published to
          </label>
          <Input
            id="documents-published-to"
            name="published_to"
            type="date"
            defaultValue={query.published_to ?? ""}
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <Button type="submit" variant="primary">
          Search
        </Button>
        <Button variant="ghost" asChild>
          <Link href="/documents">Clear filters</Link>
        </Button>
      </div>
    </form>
  );
}
