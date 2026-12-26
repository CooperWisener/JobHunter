import type { Finished, Running, Saved, SearchForm, Summary } from "./types";

export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly field?: string) {
    super(message);
  }
}

async function send(path: string, method = "GET", body?: unknown): Promise<Response> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("JobHunter has stopped. Start it again, then reload this page.", 0);
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new ApiError(err.error ?? "Something went wrong. The newest file in the logs folder has the details.", res.status, err.field);
  }
  return res;
}

const json = async <T,>(path: string, method?: string, body?: unknown): Promise<T> => (await send(path, method, body)).json();

export const api = {
  cities: (q: string) => json<string[]>(`/cities?q=${encodeURIComponent(q)}`),
  recent: () => json<{ running: string | null; recent: Summary[] }>("/searches"),
  start: (form: SearchForm) => json<{ id: string }>("/searches", "POST", form),
  search: (id: string) => json<Finished | Running>(`/searches/${encodeURIComponent(id)}`),
  cancel: (id: string) => json<{ cancelled: boolean }>(`/searches/${id}/cancel`, "POST"),
  saved: () => json<Saved[]>("/saved"),
  save: (form: SearchForm) => json<Saved[]>("/saved", "POST", form),
  unsave: (id: number) => json<Saved[]>(`/saved/${id}`, "DELETE"),
  async download(id: string, format: "xlsx" | "csv", ids: string[] | null) {
    const res = await send(`/searches/${id}/export`, "POST", { format, ids });
    const name = /filename="(.+?)"/.exec(res.headers.get("Content-Disposition") ?? "")?.[1] ?? `jobs.${format}`;
    const url = URL.createObjectURL(await res.blob());
    const a = Object.assign(document.createElement("a"), { href: url, download: name });
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
    return name;
  },
};
