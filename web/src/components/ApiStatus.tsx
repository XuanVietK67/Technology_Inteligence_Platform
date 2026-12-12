export interface ApiStatusProps {
  status: "ok" | "down";
}

export function ApiStatus({ status }: ApiStatusProps) {
  return (
    <p
      role="status"
      className={
        status === "ok"
          ? "text-sm font-medium text-emerald-700 dark:text-emerald-400"
          : "text-sm font-medium text-red-700 dark:text-red-400"
      }
    >
      API: {status}
    </p>
  );
}
