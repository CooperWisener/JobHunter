import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { CopyRow } from "./CopyRow";
import { EmployerForm, useEmployerForm } from "./EmployerForm";
import { DownloadIcon, LinkIcon, PrevIcon } from "./icons";
import { dateText, kitGroups } from "./logic";
import { NotesBox } from "./NotesBox";
import type { Job, Kit, Tracking } from "./types";

interface Props { job: Job; kit: Kit | null; track: Tracking; onBack: () => void }
interface FormProps extends Props { searchId: string; onFormOpen: (open: boolean) => void }

/** Your saved answers next to a job, ready to copy into the employer's form. You always submit it yourself. */
export function ApplyPanel({ job: j, kit, track, onBack }: Props) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), [j.id]);

  return (
    <>
      <div className="panel-body">
        <button type="button" className="button plain back" onClick={onBack}><PrevIcon />Job details</button>
        <h2 id="panel-title" ref={heading} tabIndex={-1}>Apply to {j.title}</h2>
        <p className="panel-company">{[j.company, j.location].filter(Boolean).join(", ")}</p>
        <p className="note">The listing opened in a new tab. Copy what you need from here, then review and submit it there.</p>
        <a className="button" href={j.link} target="_blank" rel="noopener noreferrer">Open the listing again<LinkIcon /><span className="sr">(opens a new tab)</span></a>
        <Answers kit={kit} />
      </div>
      <DidYouApply key={j.id} job={j} track={track} onBack={onBack} />
    </>
  );
}

/** Trial: the employer's own form beside your answers, when the employer allows it. */
export function ApplyInApp({ job: j, kit, track, searchId, onBack, onFormOpen }: FormProps) {
  const form = useEmployerForm(searchId, j);
  const [view, setView] = useState<"form" | "answers">("form"); // on narrow screens there's only room for one
  const heading = useRef<HTMLHeadingElement>(null);
  const shown = form.state === "shown";
  useEffect(() => heading.current?.focus(), [j.id]);
  useEffect(() => { onFormOpen(shown); return () => onFormOpen(false); }, [shown, onFormOpen]);

  return (
    <>
      <div className={shown ? "with-form" : "no-form"} data-view={view}>
        {shown && (
          <div className="tabs" role="group" aria-label="Show">
            <button type="button" aria-pressed={view === "form"} onClick={() => setView("form")}>Form</button>
            <button type="button" aria-pressed={view === "answers"} onClick={() => setView("answers")}>Your answers</button>
          </div>
        )}
        <div className="panel-body">
          <button type="button" className="button plain back" onClick={onBack}><PrevIcon />Job details</button>
          <h2 id="panel-title" ref={heading} tabIndex={-1}>Apply to {j.title}</h2>
          <p className="panel-company">{[j.company, j.location].filter(Boolean).join(", ")}</p>
          <p className="note" role="status">{
            form.state === "checking" ? "Checking whether this employer's form can open here."
              : shown ? "This is the employer's own form, and JobHunter can't see what you type in it. Review it and submit it yourself. Showing forms here is new, so make sure you get a confirmation."
                : `${form.reason} Open the listing to apply there.`}</p>
          {form.state !== "checking" && (
            <a className={shown ? "button" : "button primary"} href={j.link} target="_blank" rel="noopener noreferrer">
              {shown ? "Open in a new tab instead" : "Open the listing"}<LinkIcon /><span className="sr">(opens a new tab)</span></a>
          )}
          <Answers kit={kit} newTab={shown} />
        </div>
        {shown && <EmployerForm url={form.url} company={j.company} />}
      </div>
      <DidYouApply key={j.id} job={j} track={track} onBack={onBack} />
    </>
  );
}

/** `newTab` keeps a half-filled form open while the profile is edited. */
function Answers({ kit, newTab }: { kit: Kit | null; newTab?: boolean }) {
  const target = newTab ? "_blank" : undefined;
  const groups = kit ? kitGroups(kit.profile) : [];
  if (!kit || (!groups.length && !kit.resumes.length)) {
    return (
      <div className="empty">
        <h3>Your answers will show up here</h3>
        <p>Save your contact details, resume and common answers once, and copy them into every application.</p>
        <a className="button primary" href="#/profile" target={target}>Set up your profile</a>
      </div>
    );
  }
  return (
    <div className="answers">
      {kit.resumes.length > 0 && (
        <section>
          <h3>Resume</h3>
          {kit.resumes.map((r) => (
            <div className="resume-row" key={r.id}>
              <CopyRow label={`${r.name} file path`} value={r.name} copy={r.path} action="Copy file path" show={false} />
              <a className="icon-button" href={api.resumeUrl(r.id)} download aria-label={`Download ${r.name}`} title="Download"><DownloadIcon /></a>
            </div>
          ))}
          <p className="hint">When a form asks for your resume, paste the file path into the File name box.</p>
        </section>
      )}
      {groups.map((g) => (
        <section key={g.title}><h3>{g.title}</h3>{g.rows.map(([label, value], i) => <CopyRow key={i} label={label} value={value} />)}</section>
      ))}
      <p className="hint"><a href="#/profile" target={target}>Edit your profile</a></p>
    </div>
  );
}

/** Nothing is marked as applied until the person says they did. */
function DidYouApply({ job: j, track, onBack }: { job: Job; track: Tracking; onBack: () => void }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const run = async (work: () => Promise<void>) => {
    setBusy(true); setError("");
    try { await work(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  return (
    <div className="did-apply">
      {j.application ? <Applied job={j} track={track} /> : (
        <>
          <h3>Did you apply?</h3>
          <div className="buttons">
            <button type="button" className="button primary" disabled={busy} onClick={() => run(() => track.applied(j))}>Yes, mark as applied</button>
            <button type="button" className="button" onClick={onBack}>Not yet</button>
          </div>
        </>
      )}
      {error && <p className="error" role="alert">{error}</p>}
    </div>
  );
}

/** When this job was applied to, with notes. */
export function Applied({ job: j, track }: { job: Job; track: Tracking }) {
  const [error, setError] = useState("");
  const a = j.application!;
  return (
    <div className="applied">
      <div className="applied-line">
        <p role="status"><b>You applied on {dateText(a.applied_on)}</b></p>
        <button type="button" className="button plain" onClick={() => track.remove(a.id).catch((e: Error) => setError(e.message))}>I didn't apply</button>
      </div>
      <NotesBox key={a.id} value={a.notes} onSave={(notes) => track.notes(a.id, notes)} />
      {error && <p className="error" role="alert">{error}</p>}
    </div>
  );
}
