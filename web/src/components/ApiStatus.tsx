import { Badge } from "@/design-system/core/ui/badge/badge";

export interface ApiStatusProps {
  status: "ok" | "down";
}

export function ApiStatus({ status }: ApiStatusProps) {
  return (
    <Badge role="status" variant={status === "ok" ? "success" : "danger"}>
      API: {status}
    </Badge>
  );
}
