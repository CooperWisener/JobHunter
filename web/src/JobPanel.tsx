import { useEffect, useRef, useState } from "react";
import { Applied, ApplyInApp, ApplyPanel } from "./ApplyPanel";
import { CloseIcon, LinkIcon, NextIcon, PrevIcon } from "./icons";
import { parseDescription, postedText } from "./logic";
import { LevelTag } from "./LevelTag";
import type { Job, Kit, Tracking } from "./types";

interface Props { job: Job; searchId: string; position: string; kit: Kit | null; track: Tracking; applying: boolean; onApplying: (on: boolean) => void; onClose: () => void; onPrev?: () => void; onNext?: () => void }

/** Slides in from the right with everything about one job. Escape or a click outside closes it. */
export function JobPanel({ job: j, searchId, position, kit, track, applying, onApplying, onClose, onPrev, onNext }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const body = useRef<HTMLDivElement>(null);

  const apply = useRef<HTMLElement | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [leave, setLeave] = useState<{ go: () => void } | null>(null);
  const stay = useRef<HTMLButtonElement>(null);
  const typed = formOpen && !j.application; // we can't see into the form, so assume something was typed

  /** Leaving an open form throws away what was typed in it, so ask first. */
  const guard = (go: () => void) => () => { if (typed) setLeave({ go }); else go(); };
  const keepGoing = () => { setLeave(null); dialog.current?.querySelector("h2")?.focus(); };
  const escape = () => { if (leave) keepGoing(); else guard(onClose)(); };
  useEffect(() => { if (leave) stay.current?.focus(); }, [leave]);
  useEffect(() => {
    if (!typed) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    addEventListener("beforeunload", warn);
    return () => removeEventListener("beforeunload", warn);
  }, [typed]);
  const back = guard(() => { onApplying(false); requestAnimationFrame(() => apply.current?.focus()); });
  const applyProps = { job: j, kit, track, onBack: back };

  useEffect(() => {
    const d = dialog.current!;
    d.showModal();
    return () => d.close();
  }, []);
  useEffect(() => { body.current?.scrollTo(0, 0); }, [j.id]);

  const facts: [string, string][] = [
    ["Experience needed", j.experience], ["Yearly pay", j.pay || "Not listed"], ["Why this level", j.level_reason],
    ["Posted", j.date_posted ? `${j.date_posted} (${postedText(j.date_posted).toLowerCase()})` : "Not listed"],
    ["Collected", j.date_collected ?? ""], ["Found on", j.source], ["Title match", `${j.match}% for ${j.searched_title}`],
  ];

  return (
    <dialog ref={dialog} className="panel" aria-labelledby="panel-title" onCancel={(e) => { e.preventDefault(); escape(); }}
      // Browsers let a second Escape close a dialog no matter what the page says, so handle the key before they do.
      onKeyDown={(e) => { if (e.key === "Escape") { e.preventDefault(); escape(); } }}
      onClose={() => { if (typed) { dialog.current?.showModal(); setLeave({ go: onClose }); } else onClose(); }}
      onClick={(e) => { if (e.target === e.currentTarget) guard(onClose)(); }}>
      <div className="panel-inner">
        <div className="panel-bar">
          <button type="button" className="icon-button" aria-label="Previous job" title="Previous job" disabled={!onPrev} onClick={onPrev && guard(onPrev)}><PrevIcon /></button>
          <button type="button" className="icon-button" aria-label="Next job" title="Next job" disabled={!onNext} onClick={onNext && guard(onNext)}><NextIcon /></button>
          <span className="hint" role="status">{position}</span>
          <button type="button" className="icon-button" aria-label="Close" title="Close" onClick={guard(onClose)}><CloseIcon /></button>
        </div>
        {leave && (
          <div className="confirm leave" role="alertdialog" aria-label="Leave this form?">
            <p>Leave this form? Anything you typed in it will be lost.</p>
            <button type="button" className="button danger" onClick={() => { setLeave(null); setFormOpen(false); leave.go(); }}>Leave it</button>
            <button ref={stay} type="button" className="button" onClick={keepGoing}>Keep going</button>
          </div>
        )}
        {applying ? (j.form ? <ApplyInApp {...applyProps} searchId={searchId} onFormOpen={setFormOpen} /> : <ApplyPanel {...applyProps} />) : (
        <div className="panel-body" ref={body} tabIndex={-1}>
          <h2 id="panel-title">{j.title}</h2>
          <p className="panel-company">{[j.company, j.location].filter(Boolean).join(", ")}</p>
          <div className="panel-actions">
            {j.form ? <button ref={(el) => { apply.current = el; }} type="button" className={j.application ? "button" : "button primary"} onClick={() => onApplying(true)}>{j.application ? "Open again" : "Apply"}</button>
              : j.link && <a ref={(el) => { apply.current = el; }} className={j.application ? "button" : "button primary"} href={j.link} target="_blank" rel="noopener noreferrer" onClick={() => onApplying(true)}>{j.application ? "Open again" : "Apply"}<LinkIcon /><span className="sr">(opens a new tab)</span></a>}
            <LevelTag level={j.level} />
          </div>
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
