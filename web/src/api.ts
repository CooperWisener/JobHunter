import type { About, Application, Finished, FlagReason, ImportField, ImportResult, Kit, Profile, ReadFile, Running, Saved, SearchForm, Summary } from "./types";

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
      headers: body === undefined || body instanceof Blob ? undefined : { "Content-Type": "application/json" },
      body: body === undefined || body instanceof Blob ? body : JSON.stringify(body),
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
  about: () => json<About>("/about"),
  quit: () => send("/quit", "POST"),
  /** What closing the window now would lose, or nothing. */
  beforeClosing: (warning: string) => send("/window", "PUT", { warning }),
  /** The job on the apply screen, so the browser extension can offer to mark it as applied. */
  applying: (search: string, job: string | null) => send("/applying", "PUT", job && { search_id: search, job_id: job }),
  cities: (q: string) => json<string[]>(`/cities?q=${encodeURIComponent(q)}`),
  recent: () => json<{ running: string | null; recent: Summary[] }>("/searches"),
  start: (form: SearchForm) => json<{ id: string }>("/searches", "POST", form),
  search: (id: string) => json<Finished | Running>(`/searches/${encodeURIComponent(id)}`),
  cancel: (id: string) => json<{ cancelled: boolean }>(`/searches/${id}/cancel`, "POST"),
  saved: () => json<Saved[]>("/saved"),
  save: (form: SearchForm) => json<Saved[]>("/saved", "POST", form),
  unsave: (id: number) => json<Saved[]>(`/saved/${id}`, "DELETE"),
  profile: () => json<Kit>("/profile"),
  saveProfile: (p: Profile) => json<Kit>("/profile", "PUT", p),
  deleteProfile: () => json<Kit>("/profile", "DELETE"),
  addResume: (f: File) => json<Kit & { suggested: Partial<Profile>; readable: boolean }>(`/resumes?name=${encodeURIComponent(f.name)}`, "POST", f),
  readResume: (id: string) => json<Kit & { suggested: Partial<Profile>; readable: boolean }>(`/resumes/${id}/read`, "POST"),
  defaultResume: (id: string) => json<Kit>(`/resumes/${id}/default`, "POST"),
  removeResume: (id: string) => json<Kit>(`/resumes/${id}`, "DELETE"),
  applications: () => json<Application[]>("/applications"),
  applied: (search: string, job: string) => json<Application[]>(`/searches/${search}/jobs/${job}/applied`, "POST"),
  readFile: (f: File, columns: Partial<Record<ImportField, number | null>>) => json<ReadFile>(`/applications/read?columns=${encodeURIComponent(JSON.stringify(columns))}`, "POST", f),
  importJobs: (jobs: Omit<Application, "id">[]) => json<ImportResult>("/applications/import", "POST", jobs),
  undoImport: (batch: string) => json<Application[]>(`/applications/imports/${batch}`, "DELETE"),
  sameJob: (search: string, job: string, application: string, same: boolean) => send(`/searches/${search}/jobs/${job}/same`, "POST", { application_id: application, same }),
  setNotes: (id: string, notes: string) => json<Application[]>(`/applications/${id}`, "PUT", { notes }),
  removeApplication: (id: string) => json<Application[]>(`/applications/${id}`, "DELETE"),
  flag: (search: string, job: string, reason: FlagReason) => send(`/searches/${search}/jobs/${job}/flag`, "POST", { reason }),
  unflag: (id: string) => send(`/flagged/${id}`, "DELETE"),
  resumeUrl: (id: string) => `/api/resumes/${id}`,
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
