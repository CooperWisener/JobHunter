import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { CopyRow } from "./CopyRow";
import { DownloadIcon, LinkIcon, PrevIcon } from "./icons";
import { dateText, kitGroups } from "./logic";
import { NotesBox } from "./NotesBox";
import type { Job, Kit, Tracking } from "./types";

/** Setup steps for the browser extension that fills in forms. */
export const EXTENSION_HELP = "https://github.com/CooperWisener/JobHunter#the-browser-extension";

interface Props { job: Job; kit: Kit | null; track: Tracking; onBack: () => void }

/** Your saved answers next to a job, ready to copy into the employer's form. You always submit it yourself. */
export function ApplyPanel({ job: j, kit, track, onBack }: Props) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), [j.id]);

  // Lets the browser extension offer "Mark as applied" for this job.
  const open = !j.application;
  useEffect(() => {
    if (!open) return;
    track.applying(j);
    return () => track.applying(null);
  }, [j.id, open, track]);

  return (
    <>
      <div className="panel-body">
        <button type="button" className="button plain back" onClick={onBack}><PrevIcon />Job details</button>
        <h2 id="panel-title" ref={heading} tabIndex={-1}>Apply to {j.title}</h2>
        <p className="panel-company">{[j.company, j.location].filter(Boolean).join(", ")}</p>
        <p className="note">The listing opened in your browser. Fill it in with the <a href={EXTENSION_HELP} target="_blank" rel="noopener noreferrer">JobHunter extension<span className="sr"> (setup steps, opens in your browser)</span></a>, or copy your answers from here. Check everything, then submit it yourself.</p>
        <a className="button" href={j.link} target="_blank" rel="noopener noreferrer">Open the listing again<LinkIcon /><span className="sr">(opens in your browser)</span></a>
        <Answers kit={kit} />
      </div>
      <DidYouApply key={j.id} job={j} track={track} onBack={onBack} />
    </>
  );
}

function Answers({ kit }: { kit: Kit | null }) {
  const groups = kit ? kitGroups(kit.profile) : [];
  if (!kit || (!groups.length && !kit.resumes.length)) {
    return (
      <div className="empty">
        <h3>Your answers will show up here</h3>
        <p>Save your contact details, resume and common answers once, and copy them into every application.</p>
        <a className="button primary" href="#/profile">Set up your profile</a>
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
      <p className="hint"><a href="#/profile">Edit your profile</a></p>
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
        <p role="status"><b>{a.applied_on ? `You applied on ${dateText(a.applied_on)}` : "You applied to this job"}</b></p>
        <button type="button" className="button plain" onClick={() => (a.imported ? track.same(j, false) : track.remove(a.id)).catch((e: Error) => setError(e.message))}>{a.imported ? "That was a different job" : "I didn't apply"}</button>
      </div>
      <NotesBox key={a.id} value={a.notes} onSave={(notes) => track.notes(a.id, notes)} />
      {error && <p className="error" role="alert">{error}</p>}
    </div>
  );
}
