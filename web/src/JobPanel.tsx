import { useEffect, useRef } from "react";
import { Applied, ApplyPanel } from "./ApplyPanel";
import { CloseIcon, LinkIcon, NextIcon, PrevIcon } from "./icons";
import { parseDescription, postedText } from "./logic";
import { LevelTag } from "./LevelTag";
import type { Job, Kit, Tracking } from "./types";

interface Props { job: Job; position: string; kit: Kit | null; track: Tracking; applying: boolean; onApplying: (on: boolean) => void; onClose: () => void; onPrev?: () => void; onNext?: () => void }

/** Slides in from the right with everything about one job. Escape or a click outside closes it. */
export function JobPanel({ job: j, position, kit, track, applying, onApplying, onClose, onPrev, onNext }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const body = useRef<HTMLDivElement>(null);

  const apply = useRef<HTMLElement | null>(null);
  const back = () => { onApplying(false); requestAnimationFrame(() => apply.current?.focus()); };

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
          <h2 id="panel-title">{j.title}</h2>
          <p className="panel-company">{[j.company, j.location].filter(Boolean).join(", ")}</p>
          <div className="panel-actions">
            {j.link && <a ref={(el) => { apply.current = el; }} className={j.application ? "button" : "button primary"} href={j.link} target="_blank" rel="noopener noreferrer" onClick={() => onApplying(true)}>{j.application ? "Open again" : "Apply"}<LinkIcon /><span className="sr">(opens a new tab)</span></a>}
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
