import { createServer, type Server } from "node:http";
import type { components } from "../src/lib/api/schema";
import {
  detail,
  documents,
  health,
  PAGE_SIZE,
  trending,
} from "./fixtures";

type DocumentPage = components["schemas"]["DocumentPage"];
type TrendingPage = components["schemas"]["TrendingPage"];

function pageOf<T>(items: T[], page: number): T[] {
  const start = (page - 1) * PAGE_SIZE;
  return items.slice(start, start + PAGE_SIZE);
}

function pageNumber(value: string | null): number {
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed >= 1 ? parsed : 1;
}

export function startMock(port: number): Promise<Server> {
  const server = createServer((req, res) => {
    const url = new URL(req.url ?? "/", `http://127.0.0.1:${port}`);
    const q = url.searchParams;

    const send = (status: number, body: unknown) => {
      res.writeHead(status, { "content-type": "application/json" });
      res.end(JSON.stringify(body));
    };

    if (req.method !== "GET") {
      send(404, { detail: "Not Found" });
      return;
    }

    if (url.pathname === "/health") {
      send(200, health);
      return;
    }

    if (url.pathname === "/documents") {
      const source = q.get("source");
      const topic = q.get("topic");
      const text = q.get("q")?.toLowerCase();
      const filtered = documents.filter(
        (d) =>
          (!source || d.sources.some((s) => s === source)) &&
          (!topic || d.topics.includes(topic)) &&
          (!text || d.title.toLowerCase().includes(text)),
      );
      const page = pageNumber(q.get("page"));
      const body: DocumentPage = {
        items: pageOf(filtered, page),
        total: filtered.length,
        page,
        page_size: PAGE_SIZE,
      };
      send(200, body);
      return;
    }

    const detailMatch = /^\/documents\/(\d+)$/.exec(url.pathname);
    if (detailMatch) {
      const id = Number(detailMatch[1]);
      if (id === detail.id) {
        send(200, detail);
        return;
      }
      const summary = documents.find((d) => d.id === id);
      if (!summary) {
        send(404, { detail: "Document not found" });
        return;
      }
      send(200, { ...summary, records: [], relations: [] });
      return;
    }

    if (url.pathname === "/trending") {
      const window = q.get("window") === "7d" ? "7d" : "24h";
      const source = q.get("source");
      const topic = q.get("topic");
      const filtered = trending.filter(
        (d) =>
          (!source || d.sources.some((s) => s === source)) &&
          (!topic || d.topics.includes(topic)),
      );
      const page = pageNumber(q.get("page"));
      const body: TrendingPage = {
        window,
        items: pageOf(filtered, page),
        total: filtered.length,
        page,
        page_size: PAGE_SIZE,
      };
      send(200, body);
      return;
    }

    send(404, { detail: "Not Found" });
  });

  return new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(port, "127.0.0.1", () => resolve(server));
  });
}
