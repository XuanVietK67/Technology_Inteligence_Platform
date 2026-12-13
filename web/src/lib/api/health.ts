import type { paths } from "./schema";

export type HealthResponse =
  paths["/health"]["get"]["responses"][200]["content"]["application/json"];

export type ApiStatusValue = "ok" | "down";

export const DEFAULT_API_URL = "http://localhost:8000";
const DEFAULT_TIMEOUT_MS = 3000;

function isHealthResponse(value: unknown): value is HealthResponse {
  return (
    typeof value === "object" &&
    value !== null &&
    "status" in value &&
    (value.status === "ok" || value.status === "error")
  );
}

export async function fetchApiHealth(
  apiUrl = process.env.API_URL || DEFAULT_API_URL,
  timeoutMs = DEFAULT_TIMEOUT_MS,
): Promise<ApiStatusValue> {
  const baseUrl = apiUrl.replace(/\/+$/, "");

  try {
    const response = await fetch(`${baseUrl}/health`, {
      cache: "no-store",
      signal: AbortSignal.timeout(timeoutMs),
    });

    if (!response.ok) {
      return "down";
    }

    const body: unknown = await response.json();
    if (!isHealthResponse(body)) {
      return "down";
    }

    const status: HealthResponse["status"] = body.status;
    return status === "ok" ? "ok" : "down";
  } catch {
    return "down";
  }
}
