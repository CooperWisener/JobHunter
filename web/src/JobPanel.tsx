import { useEffect, useRef, useState, type ReactNode } from "react";
import { Applied, ApplyPanel } from "./ApplyPanel";
import { CautionIcon, CheckIcon, CloseIcon, FlagIcon, LinkIcon, NextIcon, PrevIcon } from "./icons";
import { dateText, FLAGS, parseDescription, postedText } from "./logic";
import { LevelTag } from "./LevelTag";
import type { FlagReason, Job, Kit, Tracking } from "./types";

interface Props { job: Job; position: string; kit: Kit | null; track: Tracking; applying: boolean; onApplying: (on: boolean) => void; onClose: () => void; onFlag: (reason: FlagReason) => Promise<void>; notice?: ReactNode; onPrev?: () => void; onNext?: () => void }

/** Slides in from the right with everything about one job. Escape or a click outside closes it. */
export function JobPanel({ job: j, position, kit, track, applying, onApplying, onClose, onFlag, notice, onPrev, onNext }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const body = useRef<HTMLDivElement>(null);

  const apply = useRef<HTMLElement | null>(null);
  const back = () => { onApplying(false); requestAnimationFrame(() => apply.current?.focus()); };

  useEffect(() => {
    const d = dialog.current!;
    d.showModal();
    return () => d.close();
  }, []);
  useEffect(() => { body.current?.scrollTo(0, 0); setError(""); }, [j.id]);

  // For a job applied to some other way, without going through Apply here.
  const [marking, setMarking] = useState(false);
  const [error, setError] = useState("");
  async function record(work: () => Promise<void>) {
    setMarking(true); setError("");
    try { await work(); body.current?.focus(); }        // the button goes away once it's marked
    catch (e) { setError((e as Error).message); }
    finally { setMarking(false); }
  }

  const facts: [string, string][] = [
    ["Experience needed", j.experience], ["Degree needed", j.degree ? `${j.degree}: "${j.degree_quote}"` : "Not clearly stated"], ["Yearly pay", j.pay || "Not listed"], ["Why this level", j.level_reason],
    ["Posted", j.date_posted ? `${j.date_posted} (${postedText(j.date_posted).toLowerCase()})` : "Not listed"],
    ["Collected", j.date_collected ?? ""], ["Found on", j.source], ["Title match", `${j.match}% for ${j.searched_title}`],
  ];

  return (
    <dialog ref={dialog} className="panel" aria-labelledby="panel-title" onClose={onClose}
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="panel-inner">
        <div className="panel-bar">
          <button type="button" className="icon-button" aria-label="Previous job" title="Previous job" disabled={!onPrev} onClick={onPrev}><PrevIcon /></button>
          <button type="button" className="icon-button" aria-label="Next job" title="Next job" disabled={!onNext} onClick={onNext}><NextIcon /></button>
          <span className="hint" role="status">{position}</span>
          <button type="button" className="icon-button" aria-label="Close" title="Close" onClick={onClose}><CloseIcon /></button>
        </div>
        {applying ? <ApplyPanel job={j} kit={kit} track={track} onBack={back} /> : (
        <div className="panel-body" ref={body} tabIndex={-1}>
          {notice}
          <h2 id="panel-title">{j.title}</h2>
          <p className="panel-company">{[j.company, j.location].filter(Boolean).join(", ")}</p>
          <div className="panel-actions">
            {j.link && <a ref={(el) => { apply.current = el; }} className={j.application ? "button" : "button primary"} href={j.link} target="_blank" rel="noopener noreferrer" onClick={() => onApplying(true)}>{j.application ? "Open again" : "Apply"}<LinkIcon /><span className="sr">(opens in your browser)</span></a>}
            {!j.application && <button type="button" className="button" disabled={marking} onClick={() => record(() => track.applied(j))}><CheckIcon />Mark as applied</button>}
            <LevelTag level={j.level} />
          </div>
          {!j.application && !j.flag && (
            <div className="flagging" role="group" aria-label="Flag this job and hide it">
              <span><FlagIcon />Not a fit?</span>
              {/* The next job slides into place, so the second half of a double click mustn't flag that one too. */}
              {(Object.keys(FLAGS) as FlagReason[]).map((r) => <button type="button" className="button" key={r} disabled={marking} onClick={(e) => { if (e.detail < 2) void record(() => onFlag(r)); }}>{FLAGS[r]}</button>)}
            </div>
          )}
          {j.maybe && (
            <div className="maybe" role="group" aria-label="You may have already applied">
              <p><CautionIcon /><b>You may have already applied to this job</b></p>
              <p>Your list has {j.maybe.title || "a job"} at {j.maybe.company}{j.maybe.location && `, ${j.maybe.location}`}{j.maybe.applied_on && `, applied ${dateText(j.maybe.applied_on)}`}. Is it the same one?</p>
              <div className="buttons">
                <button type="button" className="button" disabled={marking} onClick={() => record(() => track.same(j, true))}>Yes, I applied</button>
                <button type="button" className="button" disabled={marking} onClick={() => record(() => track.same(j, false))}>No, it's different</button>
              </div>
            </div>
          )}
          {j.flag && (
            <div className="applied applied-line">
              <p role="status"><b>{FLAGS[j.flag.reason]}</b>, flagged {dateText(j.flag.flagged_on)}</p>
              <button type="button" className="button plain" disabled={marking} onClick={() => record(() => track.unflag(j.flag!.id))}>Put it back</button>
            </div>
          )}
          {error && <p className="error" role="alert">{error}</p>}
          {j.application && <Applied key={j.id} job={j} track={track} />}
          <dl>{facts.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
          <div className="description">
            {j.description ? parseDescription(j.description).map((b, i) =>
              b.kind === "heading" ? <h3 key={i}>{b.lines[0]}</h3>
                : b.kind === "list" ? <ul key={i}>{b.lines.map((l, n) => <li key={n}>{l}</li>)}</ul>
                  : <p key={i}>{b.lines.join(" ")}</p>)
              : <p>The site didn't share a description. Open the listing to read it.</p>}
          </div>
        </div>
        )}
      </div>
    </dialog>
  );
}
