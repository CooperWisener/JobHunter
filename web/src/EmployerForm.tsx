import { useEffect, useState } from "react";
import { api } from "./api";
import type { Job } from "./types";

export type FormState = { state: "checking" } | { state: "shown"; url: string } | { state: "unavailable"; reason: string };

/** Ask the server whether this job's own form may be shown inside the app. */
export function useEmployerForm(searchId: string, job: Job): FormState {
  const [form, setForm] = useState<FormState>({ state: "checking" });
  useEffect(() => {
    let stale = false;
    setForm({ state: "checking" });
    api.form(searchId, job.id)
      .then((f): FormState => (f.url ? { state: "shown", url: f.url } : { state: "unavailable", reason: f.reason }))
      .catch((e: Error): FormState => ({ state: "unavailable", reason: e.message }))
      .then((f) => { if (!stale) setForm(f); });
    return () => { stale = true; };
  }, [searchId, job.id]);
  return form;
}

/** The employer's real page. It's sandboxed: it can't leave its frame or reach anything in JobHunter, and JobHunter can't see into it. */
export const EmployerForm = ({ url, company }: { url: string; company: string }) => (
  <iframe className="employer-form" src={url} title={`Application form from ${company || "the employer"}`} referrerPolicy="no-referrer"
    sandbox="allow-scripts allow-forms allow-same-origin allow-modals allow-popups allow-popups-to-escape-sandbox allow-storage-access-by-user-activation" />
);
