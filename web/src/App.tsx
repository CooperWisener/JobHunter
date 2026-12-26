import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "./api";
import { BLANK } from "./logic";
import { Results } from "./Results";
import { SearchForm } from "./SearchForm";
import type { Finished, Running, Saved, SearchForm as Form, Summary } from "./types";

const isFinished = (s: Finished | Running): s is Finished => s.status === "done" || s.status === "cancelled";
const idFromUrl = () => /^#\/search\/(\w+)$/.exec(location.hash)?.[1] ?? null;

export function App() {
  const [form, setForm] = useState<Form>(BLANK);
  const [saved, setSaved] = useState<Saved[]>([]);
  const [recent, setRecent] = useState<Summary[]>([]);
  const [running, setRunning] = useState<Running | null>(null);
  const [results, setResults] = useState<Finished | null>(null);
  const [error, setError] = useState("");
  const [starting, setStarting] = useState(false);
  const watching = useRef<string | null>(null);
  const focusResults = useRef(false);

  const refreshRecent = useCallback(() => api.recent().then((r) => { setRecent(r.recent); return r; }), []);

  /** Show a search: follow it while it runs, then show its jobs. */
  const show = useCallback(async (id: string, fillForm: boolean, focus = true) => {
    watching.current = id;
    if (idFromUrl() !== id) history.replaceState(null, "", `#/search/${id}`);
    let first = true, misses = 0;
    while (watching.current === id) {
      try {
        const s = await api.search(id);
        if (watching.current !== id) return;
        misses = 0;
        if (first && fillForm) setForm(s.request);
        first = false;
        if (isFinished(s)) {
          setRunning(null); setResults(s);
          void refreshRecent();
          focusResults.current = focus;
          return;
        }
        if (s.status === "failed") { setRunning(null); setError(s.error ?? "The search failed."); return; }
        setResults(null); setRunning(s);
      } catch (e) {
        // One missed check can be a blip. Several mean the server has stopped.
        if (!(e instanceof ApiError && e.status === 0) || ++misses >= 3) {
          setRunning(null); setError((e as Error).message);
          if (e instanceof ApiError && e.status === 404) history.replaceState(null, "", location.pathname);
          return;
        }
      }
      await new Promise((r) => setTimeout(r, 1000));
    }
  }, [refreshRecent]);

  useEffect(() => {
    api.saved().then(setSaved).catch((e) => setError(e.message));
    refreshRecent().then((r) => {
      const id = r.running ?? idFromUrl();
      if (id) void show(id, true, false);
      else if (r.recent[0]) setForm({ ...r.recent[0].request, title: "" }); // keep your usual city and filters
    }).catch((e) => setError(e.message));
    return () => { watching.current = null; };
  }, [refreshRecent, show]);

  // Once new results are on the page, move there so keyboard and screen reader users land on them.
  useEffect(() => {
    if (results && !running && focusResults.current) {
      focusResults.current = false;
      document.getElementById("results-heading")?.focus();
    }
  }, [results, running]);

  async function search() {
    setError("");
    if (form.remote !== "only" && !form.cities.length) {
      setError("Add at least one city, or choose remote only.");
      document.getElementById("city")?.focus();
      return;
    }
    if (!form.levels.length) return setError("Tick at least one experience level.");
    if (!form.sites.length) return setError("Tick at least one site to look on.");
    setStarting(true);
    try {
      const { id } = await api.start(form);
      void show(id, false);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setStarting(false);
    }
  }

  const keep = (change: Promise<Saved[]>) => { setError(""); change.then(setSaved).catch((e) => setError(e.message)); };

  return (
    <>
      <header className="top">
        <h1>JobHunter</h1>
        {recent.length > 0 && (
          <details className="recent">
            <summary>Recent searches</summary>
            <ul>
              {recent.map((r) => (
                <li key={r.id}>
                  <button type="button" disabled={!!running} onClick={(e) => { e.currentTarget.closest("details")!.open = false; setError(""); void show(r.id, true); }}>
                    <b>{r.request.title}</b>
                    <span>{r.request.remote === "only" ? "Remote" : r.request.cities.join("; ")}</span>
                    <span>{r.count} {r.count === 1 ? "job" : "jobs"}, {new Date(r.finished_at).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}</span>
                  </button>
                </li>
              ))}
            </ul>
          </details>
        )}
      </header>
      <main>
        <SearchForm form={form} onChange={(f) => { setForm(f); setError(""); }} onSearch={search} busy={starting || !!running} error={error}
          saved={saved} onSave={() => keep(api.save({ ...form, title: form.title.trim() }))} onUnsave={(id) => keep(api.unsave(id))} />
        {running && <Progress run={running} />}
        {results && !running && <Results key={results.id} search={results} />}
      </main>
    </>
  );
}

function Progress({ run }: { run: Running }) {
  const { total, done, found, searched, problems } = run.progress;
  const cancelling = run.status === "cancelling";
  return (
    <section className="progress" aria-label="Search progress">
      <p role="status">
        {cancelling ? "Cancelling after the current search" : `Looking for ${searched || run.request.title}`}
      </p>
      <progress max={total || 1} value={done} aria-label="Searches finished" />
      <p className="hint">{done} of {total} searches finished, {found} listings so far</p>
      {Object.entries(problems).map(([site, what]) => <p className="problem" key={site}>{site[0].toUpperCase() + site.slice(1)} {what}. The other sites are still running.</p>)}
      <button type="button" className="secondary" disabled={cancelling} onClick={() => void api.cancel(run.id).catch(() => {})}>Cancel search</button>
    </section>
  );
}
