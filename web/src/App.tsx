import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError } from "./api";
import { HistoryIcon, SearchIcon } from "./icons";
import { Library } from "./Library";
import { BLANK, listText, siteName } from "./logic";
import { Results } from "./Results";
import { SearchForm, type FormErrors } from "./SearchForm";
import { ThemeToggle } from "./ThemeToggle";
import type { Finished, Running, Saved, SearchForm as Form, Summary } from "./types";

const isFinished = (s: Finished | Running): s is Finished => s.status === "done" || s.status === "cancelled";
const idFromUrl = () => /^#\/search\/(\w+)$/.exec(location.hash)?.[1] ?? null;
const sameTitles = (a: string[], b: string[]) => a.join("\n").toLowerCase() === b.join("\n").toLowerCase();

export function App() {
  const [form, setForm] = useState<Form>(BLANK);
  const [errors, setErrors] = useState<FormErrors>({});
  const [saved, setSaved] = useState<Saved[]>([]);
  const [recent, setRecent] = useState<Summary[]>([]);
  const [running, setRunning] = useState<Running | null>(null);
  const [results, setResults] = useState<Finished | null>(null);
  const [starting, setStarting] = useState(false);
  const latest = useRef(form); // up to date even between renders, e.g. when leaving a box and pressing Search in one click
  const watching = useRef<string | null>(null);
  const focusResults = useRef(false);

  const fill = useCallback((next: Form) => { latest.current = next; setForm(next); setErrors({}); }, []);
  const change = useCallback((part: Partial<Form>) => {
    latest.current = { ...latest.current, ...part };
    setForm(latest.current);
    setErrors((old) => Object.fromEntries(Object.entries(old).filter(([k]) => k !== "form" && !(k in part) && !(k === "cities" && "remote" in part))));
  }, []);
  const fail = useCallback((e: unknown) => setErrors({ form: (e as Error).message }), []);
  const refreshRecent = useCallback(() => api.recent().then((r) => { setRecent(r.recent); return r; }), []);

  /** Show a search: follow it while it runs, then show its jobs. */
  const show = useCallback(async (id: string, fillForm: boolean, focus = true) => {
    watching.current = id;
    if (idFromUrl() !== id) history.pushState(null, "", `#/search/${id}`);
    let first = true, misses = 0;
    while (watching.current === id) {
      try {
        const s = await api.search(id);
        if (watching.current !== id) return;
        misses = 0;
        if (first && fillForm) fill(s.request);
        first = false;
        if (isFinished(s)) {
          focusResults.current = focus;
          setRunning(null); setResults(s);
          void refreshRecent().catch(() => {});
          return;
        }
        if (s.status === "failed") { setRunning(null); setErrors({ form: s.error ?? "The search failed." }); return; }
        setResults(null); setRunning(s);
      } catch (e) {
        if (watching.current !== id) return;
        // One missed check can be a blip. Several mean the server has stopped.
        if (!(e instanceof ApiError && e.status === 0) || ++misses >= 3) {
          setRunning(null); fail(e);
          if (e instanceof ApiError && e.status === 404) { setResults(null); history.replaceState(null, "", location.pathname); }
          return;
        }
      }
      await new Promise((r) => setTimeout(r, 1000));
    }
  }, [fail, fill, refreshRecent]);

  useEffect(() => {
    api.saved().then(setSaved).catch(fail);
    refreshRecent().then((r) => {
      const id = r.running ?? idFromUrl();
      if (id) void show(id, true, false);
      else if (r.recent[0]) fill({ ...r.recent[0].request, titles: [] }); // keep your usual cities and filters
    }).catch(fail);
    return () => { watching.current = null; };
  }, [fail, fill, refreshRecent, show]);

  // The browser's Back and Forward buttons move between results and the start page.
  useEffect(() => {
    const onMove = () => {
      if (running) return;
      const id = idFromUrl();
      if (id) void show(id, true); else { watching.current = null; setResults(null); }
    };
    addEventListener("popstate", onMove);
    return () => removeEventListener("popstate", onMove);
  }, [running, show]);

  // Once new results are on the page, move there so keyboard and screen reader users land on them.
  useEffect(() => {
    if (results && !running && focusResults.current) {
      focusResults.current = false;
      document.getElementById("results-heading")?.focus();
    }
  }, [results, running]);

  /** What's missing, or nothing if the form is ready. */
  function problems(f: Form): FormErrors {
    const e: FormErrors = {};
    if (!f.titles.length) e.titles = "Add at least one job title.";
    if (f.remote !== "only" && !f.cities.length) e.cities = "Add at least one city, or choose remote jobs only.";
    if (!f.levels.length) e.levels = "Choose at least one of Entry, Mid or Senior.";
    if (!f.sites.length) e.sites = "Choose at least one job site.";
    return e;
  }

  function ready(): boolean {
    const e = problems(latest.current);
    setErrors(e);
    document.getElementById(e.titles ? "titles" : e.cities ? "cities" : "")?.focus();
    return !Object.keys(e).length;
  }

  async function search() {
    if (!ready()) return;
    setStarting(true);
    try {
      void show((await api.start(latest.current)).id, false);
    } catch (e) {
      const field = e instanceof ApiError ? e.field : undefined;
      if (field && ["titles", "cities", "levels", "sites"].includes(field)) setErrors({ [field]: (e as Error).message });
      else fail(e);
    } finally {
      setStarting(false);
    }
  }

  const mine = saved.find((s) => sameTitles(s.request.titles, form.titles));
  const isSaved = !!mine && JSON.stringify(mine.request) === JSON.stringify({ ...form, titles: mine.request.titles });
  const save = () => { if (!isSaved && ready()) api.save(latest.current).then(setSaved).catch(fail); };

  const pastTitles = useMemo(
    () => [...new Set([...saved.flatMap((s) => s.request.titles), ...recent.flatMap((r) => r.searched)])], [saved, recent]);

  function home() {
    if (running) return;
    watching.current = null;
    if (idFromUrl()) history.pushState(null, "", location.pathname);
    setResults(null);
  }

  const closeMenu = () => document.getElementById("library-menu")?.hidePopover();
  const library = (
    <Library saved={saved} recent={recent} busy={!!running}
      onUse={(s) => { closeMenu(); fill(s.request); }}
      onRemove={(id) => api.unsave(id).then(setSaved).catch(fail)}
      onOpen={(id) => { closeMenu(); void show(id, true); }} />
  );
  const atHome = !running && !results;

  return (
    <>
      <header className="top">
        <button type="button" className="brand" onClick={home} aria-label="JobHunter, start page"><span><SearchIcon /></span>JobHunter</button>
        <div className="top-actions">
          {!atHome && <button type="button" className="button plain" popoverTarget="library-menu"><HistoryIcon />Saved and recent</button>}
          <ThemeToggle />
        </div>
      </header>
      {!atHome && <div id="library-menu" popover="auto" className="menu">{library}</div>}
      <div className="layout">
        <SearchForm form={form} errors={errors} busy={starting || !!running} saved={isSaved} pastTitles={pastTitles}
          onChange={change} onSearch={search} onSave={save} />
        <main>
          {running ? <Progress run={running} /> : results ? <Results key={results.id} search={results} /> : (
            <>
              <h1>Find jobs across Indeed, Glassdoor and LinkedIn</h1>
              <p className="lead">Search several job titles and cities at once, see the experience each job asks for, and download the list.</p>
              {library}
            </>
          )}
        </main>
      </div>
    </>
  );
}

function Progress({ run }: { run: Running }) {
  const { total, done, found, searched, problems, waiting } = run.progress;
  const cancelling = run.status === "cancelling";
  return (
    <section className="progress" aria-label="Search progress">
      <h1 role="status">{cancelling ? "Cancelling after the current search" : "Searching"}</h1>
      <p className="hint">{listText(searched.length ? searched : run.request.titles)}</p>
      <progress max={total || 1} value={done} aria-label="Searches finished" />
      <div className="progress-line">
        <p>{done} of {total} searches finished, {found} listings so far</p>
        <button type="button" className="button" disabled={cancelling} onClick={() => void api.cancel(run.id).catch(() => {})}>Cancel</button>
      </div>
      {!cancelling && waiting.map((site) => <p className="note warn" role="status" key={site}>{siteName(site)} refused a search. Trying it again in about a minute.</p>)}
      {Object.entries(problems).map(([site, what]) => <p className="note warn" key={site}>{siteName(site)} {what}. The other sites are still running.</p>)}
    </section>
  );
}
