import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError } from "./api";
import { ApplicationsPage } from "./ApplicationsPage";
import { HistoryIcon, ListIcon, PersonIcon, PrevIcon, QuitIcon, SearchIcon } from "./icons";
import { Library } from "./Library";
import { BLANK, listText, siteName } from "./logic";
import { ProfilePage } from "./ProfilePage";
import { Results } from "./Results";
import { SearchForm, type FormErrors } from "./SearchForm";
import { ThemeToggle } from "./ThemeToggle";
import type { About, Application, Finished, Kit, Running, Saved, SearchForm as Form, Summary, Tracking } from "./types";

const NEWEST = "https://github.com/CooperWisener/JobHunter/releases/latest";
/** True in JobHunter's own window, and false if the page was opened in a browser. */
const IN_WINDOW = new URLSearchParams(location.search).has("window");
const isFinished = (s: Finished | Running): s is Finished => s.status === "done" || s.status === "cancelled";
const idFromUrl = () => /^#\/search\/(\w+)$/.exec(location.hash)?.[1] ?? null;
type Page = "search" | "profile" | "applications";
const pageFromUrl = (): Page => (location.hash === "#/profile" ? "profile" : location.hash === "#/applications" ? "applications" : "search");
const sameTitles = (a: string[], b: string[]) => a.join("\n").toLowerCase() === b.join("\n").toLowerCase();

export function App() {
  const [form, setForm] = useState<Form>(BLANK);
  const [errors, setErrors] = useState<FormErrors>({});
  const [saved, setSaved] = useState<Saved[]>([]);
  const [recent, setRecent] = useState<Summary[]>([]);
  const [running, setRunning] = useState<Running | null>(null);
  const [results, setResults] = useState<Finished | null>(null);
  const [starting, setStarting] = useState(false);
  const [page, setPage] = useState<Page>(pageFromUrl);
  const [kit, setKit] = useState<Kit | null>(null);
  const [applications, setApplications] = useState<Application[]>([]);
  const [kitError, setKitError] = useState("");
  const [about, setAbout] = useState<About | null>(null);
  const [stopped, setStopped] = useState(false);
  const [unsaved, setUnsaved] = useState(false);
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
    if (pageFromUrl() === "search" && idFromUrl() !== id) history.pushState(null, "", `#/search/${id}`);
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
    api.about().then(setAbout).catch(() => {}); // only adds the Quit button and version
    Promise.all([api.profile(), api.applications()]).then(([k, a]) => { setKit(k); setApplications(a); }).catch((e: Error) => setKitError(e.message));
    refreshRecent().then((r) => {
      const id = r.running ?? idFromUrl();
      if (id) void show(id, true, false);
      else if (r.recent[0]) fill({ ...r.recent[0].request, titles: [] }); // keep your usual cities and filters
    }).catch(fail);
    return () => { watching.current = null; };
  }, [fail, fill, refreshRecent, show]);

  // Links in the app, and the browser's Back and Forward buttons, move between results, the start page and the other pages.
  useEffect(() => {
    const onMove = () => {
      setPage(pageFromUrl());
      const id = idFromUrl();
      if (pageFromUrl() !== "search" || running || (id && id === results?.id)) return;
      if (id) void show(id, true); else { watching.current = null; setResults(null); }
    };
    addEventListener("popstate", onMove);
    return () => removeEventListener("popstate", onMove);
  }, [running, results, show]);

  const closing = running ? "A search is still running. Close JobHunter and lose it?"
    : unsaved ? "Your profile has changes you haven't saved. Close JobHunter and lose them?" : "";
  useEffect(() => { if (IN_WINDOW) void api.beforeClosing(closing).catch(() => {}); }, [closing]);

  const firstPage = useRef(true);
  useEffect(() => {
    if (firstPage.current) { firstPage.current = false; return; }
    if (page === "search") return;
    scrollTo(0, 0);
    document.querySelector<HTMLElement>(`[data-page="${page}"] h1`)?.focus();
  }, [page]);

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

  const resultsId = results?.id;
  const track = useMemo<Tracking>(() => {
    const refresh = async () => {
      if (!resultsId) return;
      const fresh = await api.search(resultsId); // the server knows which other listings are the same job
      if (isFinished(fresh)) setResults((now) => (now?.id === fresh.id ? fresh : now));
    };
    const change = async (work: Promise<Application[]>) => { setApplications(await work); await refresh(); };
    return {
      reload: (next) => change(Promise.resolve(next)),
      applied: (job) => change(api.applied(resultsId!, job.id)),
      notes: (id, notes) => change(api.setNotes(id, notes)),
      remove: (id) => change(api.removeApplication(id)),
      applying: (job) => void api.applying(resultsId!, job?.id ?? null).catch(() => {}),
      same: async (job, same) => { await api.sameJob(resultsId!, job.id, (job.maybe ?? job.application)!.id, same); await refresh(); },
      flag: async (job, reason) => { await api.flag(resultsId!, job.id, reason); await refresh(); },
      unflag: async (id) => { await api.unflag(id); await refresh(); },
    };
  }, [resultsId]);

  // The extension can mark a job as applied while you're in the browser. Pick that up on return.
  useEffect(() => {
    const look = () => void api.applications().then((next) => {
      if (JSON.stringify(next) !== JSON.stringify(applications)) void track.reload(next);
    }).catch(() => {});
    addEventListener("focus", look);
    return () => removeEventListener("focus", look);
  }, [applications, track]);

  function home() {
    setPage("search");
    if (running) return history.pushState(null, "", `#/search/${running.id}`);
    watching.current = null;
    if (location.hash) history.pushState(null, "", location.pathname);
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

  function quit() {
    if (running && !confirm("A search is still running. Quit and lose it?")) return;
    watching.current = null;
    api.quit().then(() => setStopped(true)).catch(fail);
  }
  if (stopped) return (
    <main className="stopped">
      <h1 tabIndex={-1} ref={(h) => h?.focus()}>JobHunter has stopped</h1>
      <p className="lead">You can close this tab. Open JobHunter from your apps when you need it again.</p>
    </main>
  );

  return (
    <>
      <header className="top">
        <button type="button" className="brand" onClick={home} aria-label="JobHunter, start page"><span><SearchIcon /></span>JobHunter</button>
        <div className="top-actions">
          {page === "search" && !atHome && <button type="button" className="button plain" popoverTarget="library-menu"><HistoryIcon />Saved and recent</button>}
          <a className="button plain" href="#/applications" aria-current={page === "applications" ? "page" : undefined}><ListIcon />Applications</a>
          <a className="button plain" href="#/profile" aria-current={page === "profile" ? "page" : undefined}><PersonIcon />Profile</a>
          {about?.can_quit && !IN_WINDOW && <button type="button" className="button plain" onClick={quit}><QuitIcon />Quit</button>}
          <ThemeToggle />
        </div>
      </header>
      {page === "search" && !atHome && <div id="library-menu" popover="auto" className="menu">{library}</div>}
      {/* Pages stay in place while hidden, so filters and half-typed details are still there on return. */}
      <main className="page" hidden={page === "search"}>
        <a className="button plain back" href={running || results ? `#/search/${(running ?? results)!.id}` : "#/"}><PrevIcon />{running || !results ? "Back to search" : "Back to results"}</a>
        {kitError && <p className="error" role="alert">{kitError}</p>}
        <div data-page="profile" hidden={page !== "profile"}>{kit && <ProfilePage kit={kit} onKit={setKit} onUnsaved={setUnsaved} />}</div>
        {kit && page === "applications" && <div data-page="applications"><ApplicationsPage applications={applications} track={track} /></div>}
      </main>
      <div className="layout" hidden={page !== "search"}>
        <SearchForm form={form} errors={errors} busy={starting || !!running} saved={isSaved} pastTitles={pastTitles}
          onChange={change} onSearch={search} onSave={save} />
        <main>
          {running ? <Progress run={running} /> : results ? <Results key={results.id} search={results} active={page === "search"} kit={kit} track={track} /> : (
            <>
              <h1>Find jobs across Indeed, Glassdoor and LinkedIn</h1>
              <p className="lead">Search several job titles and cities at once, see the experience each job asks for, and download the list.</p>
              {library}
              {about?.version && <p className="hint version">Version {about.version}. <a href={NEWEST} target="_blank" rel="noopener noreferrer">Get the newest version<span className="sr"> (opens in your browser)</span></a></p>}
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
