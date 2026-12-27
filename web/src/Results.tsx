import { useMemo, useState } from "react";
import { api } from "./api";
import { CautionIcon, DownloadIcon, FlagIcon, PrevIcon } from "./icons";
import { JobPanel } from "./JobPanel";
import { LevelTag } from "./LevelTag";
import { filterJobs, FLAGS, hasGraduateDegree, needsGraduateDegree, listText, placesText, postedText, siteName, sortJobs, startsDescending, type Sort, type SortKey } from "./logic";
import type { Finished, FlagReason, Job, Kit, Tracking } from "./types";

const COLUMNS: [SortKey, string][] = [
  ["title", "Job"], ["location", "Location"], ["level", "Level"], ["pay_sort", "Yearly pay"], ["date_posted", "Posted"], ["match", "Match"],
];
const SORTS: [SortKey, string][] = [
  ["match", "Best match"], ["date_posted", "Newest"], ["pay_sort", "Highest pay"], ["experience", "Least experience"],
  ["title", "Job title"], ["company", "Company"], ["location", "Location"], ["level", "Level"], ["source", "Job site"],
];

interface Props { search: Finished; active: boolean; kit: Kit | null; track: Tracking }

export function Results({ search, active, kit, track }: Props) {
  const [sort, setSort] = useState<Sort>({ key: "match", desc: true });
  const [text, setText] = useState("");
  const [level, setLevel] = useState("");
  const [title, setTitle] = useState("");
  const [openId, setOpenId] = useState<string | null>(null);
  const [hideApplied, setHideApplied] = useState(false);
  const [degreeChoice, setDegreeChoice] = useState(() => localStorage.getItem("hide-graduate")); // "yes", "no", or not chosen yet
  const hideDegree = degreeChoice ? degreeChoice === "yes" : !(kit && hasGraduateDegree(kit.profile));
  const [applyingTo, setApplyingTo] = useState<string | null>(null); // kept here so a trip to the Profile page comes back to it

  const [viewFlagged, setViewFlagged] = useState(false);
  const [undo, setUndo] = useState<{ job: Job; next: string | null } | null>(null); // the job just flagged, and the one shown after it
  const [undoError, setUndoError] = useState("");

  // Flagged jobs are kept out of everything on this page, and have a list of their own.
  const flagged = search.jobs.filter((j) => j.flag).length;
  const pool = useMemo(() => search.jobs.filter((j) => !!j.flag === viewFlagged), [search, viewFlagged]);
  const count = search.count - flagged;
  const levels = useMemo(() => [...new Set(pool.map((j) => j.level))].sort(), [pool]);
  const appliedTo = pool.filter((j) => j.application).length;
  const graduate = pool.filter((j) => needsGraduateDegree(j) && !j.application).length;
  const shown = useMemo(() => {
    // The open job stays in the list, so marking or flagging it doesn't make it vanish.
    const jobs = search.jobs.filter((j) => j.id === openId || (!!j.flag === viewFlagged && !(hideApplied && j.application) && !(hideDegree && !viewFlagged && !j.application && needsGraduateDegree(j))));
    return sortJobs(filterJobs(jobs, text, level, title), sort);
  }, [search, viewFlagged, text, level, title, sort, hideApplied, hideDegree, openId]);
  const hidden = Object.entries(search.hidden).sort((a, b) => b[1] - a[1]);
  const respelled = search.searched.filter((t) => !search.request.titles.some((x) => x.toLowerCase() === t.toLowerCase()));
  const at = shown.findIndex((j) => j.id === openId);

  function close() {
    const row = document.getElementById(`job-${openId}`); // the job last shown, which may not be the one first opened
    setOpenId(null); setApplyingTo(null);
    // The row is gone if applied jobs are hidden and this one was just marked.
    requestAnimationFrame(() => (row?.isConnected ? row : document.getElementById("results-heading"))?.focus());
  }

  /** Flag the open job and move on to the next one. */
  async function flag(reason: FlagReason) {
    const job = shown[at], next = (shown[at + 1] ?? shown[at - 1])?.id ?? null;
    await track.flag(job, reason);
    setUndo({ job, next }); setUndoError("");
    if (next) setOpenId(next); else { close(); }
  }

  async function putBack() {
    const { job } = undo!;
    try {
      const now = search.jobs.find((j) => j.id === job.id);
      if (now?.flag) await track.unflag(now.flag.id);
      setUndo(null); setOpenId(job.id);
    } catch (e) { setUndoError((e as Error).message); }
  }

  function hideGraduate(on: boolean) { localStorage.setItem("hide-graduate", on ? "yes" : "no"); setDegreeChoice(on ? "yes" : "no"); }
  function clearFilters() { setText(""); setLevel(""); setTitle(""); setHideApplied(false); }
  function switchView(on: boolean) {
    setViewFlagged(on); clearFilters(); setUndo(null);
    requestAnimationFrame(() => document.getElementById("results-heading")?.focus());
  }

  const notice = undo && (
    <div className="note undo" role="status">
      <span>{undo.job.title}{undo.job.company && ` at ${undo.job.company}`} won't show up again.</span>
      <button type="button" className="button plain" onClick={putBack}>Undo</button>
      {undoError && <span className="error">{undoError}</span>}
    </div>
  );

  function sortBy(key: SortKey) {
    setSort((s) => (s.key === key ? { key, desc: !s.desc } : { key, desc: startsDescending(key) }));
  }

  return (
    <section className="results" aria-labelledby="results-heading">
      <header className="results-head">
        <div>
          <h1 id="results-heading" tabIndex={-1}>{viewFlagged ? `${flagged} flagged ${flagged === 1 ? "job" : "jobs"}` : `${count.toLocaleString()} ${count === 1 ? "job" : "jobs"} found`}</h1>
          <p className="hint">{listText(search.searched)}, {placesText(search.request)}</p>
        </div>
        {!viewFlagged && count > 0 && <Downloads search={search} shown={shown.filter((j) => !j.flag)} all={sortJobs(pool, sort)} />}
      </header>
      {(viewFlagged || flagged > 0) && (viewFlagged
        ? <button type="button" className="button plain flag-view" onClick={() => switchView(false)}><PrevIcon />Back to your {count.toLocaleString()} {count === 1 ? "job" : "jobs"}</button>
        : <button type="button" className="button plain flag-view" onClick={() => switchView(true)}><FlagIcon />View {flagged} you flagged</button>)}
      {!openId && notice}

      {respelled.length > 0 && <p className="note">Spelling fixed. We searched for {listText(respelled)}.</p>}
      {search.status === "cancelled" && <p className="note warn">You cancelled this search, so it may be missing jobs.</p>}
      {Object.entries(search.problems).map(([site, what]) => (
        <p className="note warn" key={site}>{siteName(site)} {what}, so some of its jobs may be missing.</p>
      ))}

      {search.count === 0 ? (
        <div className="empty">
          <h2>No jobs fit this search</h2>
          <p>These changes usually help:</p>
          <ul><li>Look further back, or widen the distance</li><li>Choose more experience levels</li><li>Allow loosely related titles</li></ul>
        </div>
      ) : pool.length === 0 ? (
        <div className="empty">
          <h2>{viewFlagged ? "No flagged jobs left here" : "You've flagged every job in this search"}</h2>
          <p>{viewFlagged ? "They're all back in your results." : "Try another search, or look over the ones you flagged."}</p>
        </div>
      ) : (
        <>
          {search.searched.length > 1 && (
            <div className="tabs" role="group" aria-label="Show jobs for">
              {["", ...search.searched].map((t) => (
                <button type="button" key={t} aria-pressed={title === t} onClick={() => setTitle(t)}>
                  {t || "All titles"} <span>{t ? pool.filter((j) => j.searched_title === t).length : pool.length}</span>
                </button>
              ))}
            </div>
          )}
          <div className="toolbar">
            <label className="field grow"><span className="label">Filter results</span>
              <input type="search" value={text} placeholder="Title, company or city" onChange={(e) => setText(e.target.value)} /></label>
            <label className="field"><span className="label">Level</span>
              <select value={level} onChange={(e) => setLevel(e.target.value)}>
                <option value="">All levels</option>{levels.map((l) => <option key={l} value={l}>{l === "Unclear" ? "Not stated" : l}</option>)}
              </select></label>
            <label className="field"><span className="label">Sort by</span>
              <select value={sort.key} onChange={(e) => { const key = e.target.value as SortKey; setSort({ key, desc: startsDescending(key) }); }}>
                {SORTS.map(([key, name]) => <option key={key} value={key}>{name}</option>)}
              </select></label>
          </div>
          {graduate > 0 && !viewFlagged && <label className="check hide-applied"><input type="checkbox" checked={hideDegree} onChange={() => hideGraduate(!hideDegree)} />Hide {graduate} that {graduate === 1 ? "requires" : "require"} a master's or doctorate</label>}
          {appliedTo > 0 && <label className="check hide-applied"><input type="checkbox" checked={hideApplied} onChange={() => setHideApplied(!hideApplied)} />Hide {appliedTo} you've applied to</label>}
          <p className="count hint" role="status">{shown.length >= pool.length ? "" : `Showing ${shown.length} of ${pool.length}`}</p>

          {shown.length === 0 ? (
            <div className="empty">
              <h2>Nothing matches those filters</h2>
              <button type="button" className="button" onClick={() => { clearFilters(); if (hideDegree && graduate) hideGraduate(false); }}>Show all {pool.length} jobs</button>
            </div>
          ) : (
            <div className="table-wrap">
              {/* Explicit roles keep this a table for screen readers when the narrow layout changes its display. */}
              <table role="table">
                <thead role="rowgroup"><tr role="row">
                  {COLUMNS.map(([key, name]) => (
                    <th key={key} role="columnheader" scope="col" className={`c-${key}`} aria-sort={sort.key === key ? (sort.desc ? "descending" : "ascending") : undefined}>
                      <button type="button" onClick={() => sortBy(key)}>{name}<i aria-hidden="true" /></button>
                    </th>
                  ))}
                </tr></thead>
                <tbody role="rowgroup">{shown.map((j) => <Row key={j.id} job={j} onOpen={() => { setUndo(null); setOpenId(j.id); }} />)}</tbody>
              </table>
            </div>
          )}
        </>
      )}

      {(hidden.length > 0 || flagged > 0) && (
        <details className="left-out">
          <summary>{search.found.toLocaleString()} listings checked, {(search.found - count).toLocaleString()} left out</summary>
          <ul>{hidden.map(([why, n]) => <li key={why}><b>{n}</b> {why}</li>)}{flagged > 0 && <li><b>{flagged}</b> flagged by you</li>}</ul>
        </details>
      )}

      {active && at >= 0 && (
        <JobPanel job={shown[at]} kit={kit} track={track} applying={applyingTo === openId} onApplying={(on) => setApplyingTo(on ? openId : null)} position={`${at + 1} of ${shown.length}`} onClose={close} onFlag={flag} notice={undo?.next === openId && notice}
          onPrev={at > 0 ? () => setOpenId(shown[at - 1].id) : undefined}
          onNext={at < shown.length - 1 ? () => setOpenId(shown[at + 1].id) : undefined} />
      )}
    </section>
  );
}

function Row({ job: j, onOpen }: { job: Job; onOpen: () => void }) {
  return (
    <tr role="row" onClick={onOpen}>
      <td role="cell" className="c-title">
        <button type="button" id={`job-${j.id}`} aria-haspopup="dialog" onClick={(e) => { e.stopPropagation(); onOpen(); }}>{j.title}</button>
        <span className="sub">{j.company}</span>
        {j.application && <span className="tag applied-tag">Applied</span>}
        {j.maybe && <span className="maybe-tag" title="This looks like a job on your Applications list. Open it to check."><CautionIcon />May have applied</span>}
        {j.flag && <span className="tag applied-tag">{FLAGS[j.flag.reason]}</span>}
      </td>
      <td role="cell" className="c-location">{j.location}</td>
      <td role="cell" className="c-level"><LevelTag level={j.level} />{j.experience !== "Not listed" && <span className="sub">{j.experience}</span>}{needsGraduateDegree(j) && <span className="sub">{j.degree} required</span>}</td>
      <td role="cell" className={j.pay ? "c-pay_sort" : "c-pay_sort quiet"}>{j.pay || "Not listed"}</td>
      <td role="cell" className="c-date_posted">{postedText(j.date_posted)}<span className="sub">{j.source}</span></td>
      <td role="cell" className="c-match"><span className="sr">Match </span>{j.match}%<i aria-hidden="true"><b style={{ width: `${j.match}%` }} /></i></td>
    </tr>
  );
}

function Downloads({ search, shown, all }: { search: Finished; shown: Job[]; all: Job[] }) {
  const [only, setOnly] = useState(true);
  const [note, setNote] = useState("");
  const [failed, setFailed] = useState(false);
  const filtered = shown.length !== all.length;
  // Always send the ids, so the file is in the order on screen.
  const ids = (filtered && !only ? all : shown).map((j) => j.id);

  async function get(format: "xlsx" | "csv") {
    try {
      const name = await api.download(search.id, format, ids);
      setFailed(false); setNote(`Downloaded ${name}`);
    } catch (e) {
      setFailed(true); setNote((e as Error).message);
    }
  }

  return (
    <div className="downloads">
      <div className="buttons">
        <button type="button" className="button" disabled={!ids.length} onClick={() => get("xlsx")}><DownloadIcon />Excel</button>
        <button type="button" className="button" disabled={!ids.length} onClick={() => get("csv")}><DownloadIcon />CSV</button>
        <button type="button" className="button plain" popoverTarget="sheets-help">Use in Google Sheets</button>
      </div>
      {filtered && <label className="check"><input type="checkbox" checked={only} onChange={() => setOnly(!only)} />Only the {shown.length} showing</label>}
      <p role="status" className={failed ? "error" : "hint"}>{note}</p>
      <div id="sheets-help" popover="auto" className="help">
        <h2>Use in Google Sheets</h2>
        <ol>
          <li>Download the Excel file.</li>
          <li>Open a <a href="https://sheets.new" target="_blank" rel="noopener noreferrer">new Google Sheet</a>.</li>
          <li>Choose File, then Import, then Upload, and add the file.</li>
        </ol>
        <button type="button" className="button" popoverTarget="sheets-help" popoverTargetAction="hide">Close</button>
      </div>
    </div>
  );
}
