import { useEffect, useId, useRef, useState, type FormEvent, type HTMLAttributes, type ReactNode } from "react";
import { api } from "./api";
import { EXTENSION_HELP } from "./ApplyPanel";
import { ConfirmButton } from "./ConfirmButton";
import { CheckIcon, DownloadIcon, PlusIcon, TrashIcon, UploadIcon } from "./icons";
import { addJobs, fileSize, jobDates, matchJobs, mergeSaved, newDetails, PROFILE_LABELS, tidyProfile } from "./logic";
import type { Kit, Profile, Resume, School, Work } from "./types";

const MAX_RESUMES = 5;
const MAX_BYTES = 10 * 1024 * 1024;

interface Props { kit: Kit; onKit: (kit: Kit) => void; onUnsaved: (unsaved: boolean) => void }
type TextKey = { [K in keyof Profile]: Profile[K] extends string ? K : never }[keyof Profile];

export function ProfilePage({ kit, onKit, onUnsaved }: Props) {
  const [draft, setDraft] = useState(kit.profile);
  const [saving, setSaving] = useState(false);
  const [note, setNote] = useState<{ text: string; bad?: boolean; saved?: boolean }>({ text: "" });
  const [found, setFound] = useState<Partial<Profile> | null>(null);
  const dirty = JSON.stringify(draft) !== JSON.stringify(kit.profile);

  useEffect(() => onUnsaved(dirty), [dirty, onUnsaved]);

  // Closing or reloading the page would lose what was typed. Moving around inside the app keeps it.
  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    addEventListener("beforeunload", warn);
    return () => removeEventListener("beforeunload", warn);
  }, [dirty]);

  // The extension can add answers while this page is open. Pick them up on return, so saving here doesn't undo them.
  const latest = useRef(kit);
  latest.current = kit;
  const busy = useRef(false);
  useEffect(() => {
    const look = () => void api.profile().then((next) => {
      const before = latest.current.profile;
      if (busy.current || JSON.stringify(next.profile) === JSON.stringify(before)) return;
      setDraft((d) => mergeSaved(d, before, next.profile));
      onKit(next);
    }).catch(() => {});
    addEventListener("focus", look);
    return () => removeEventListener("focus", look);
  }, [onKit]);

  // Long enough to notice, then out of the way so it isn't still there on a later visit.
  useEffect(() => {
    if (!note.saved) return;
    const t = setTimeout(() => setNote({ text: "" }), 6000);
    return () => clearTimeout(t);
  }, [note]);

  const set = (part: Partial<Profile>) => { setDraft((d) => ({ ...d, ...part })); setNote({ text: "" }); };

  async function save(e: FormEvent) {
    e.preventDefault();
    const sent = draft;
    setSaving(true);
    busy.current = true;
    try {
      const { profile } = await api.profile();
      const next = await api.saveProfile(tidyProfile(mergeSaved(sent, latest.current.profile, profile)));
      onKit(next);
      setDraft((now) => (now === sent ? next.profile : mergeSaved(now, sent, next.profile)));
      setNote({ text: "Profile saved", saved: true });
    } catch (err) {
      setNote({ text: (err as Error).message, bad: true });
    } finally {
      busy.current = false;
      setSaving(false);
    }
  }

  async function removeAll() {
    try {
      const next = await api.deleteProfile();
      onKit(next); setDraft(next.profile); setFound(null);
      setNote({ text: "Your profile and resumes were deleted" });
    } catch (err) {
      setNote({ text: (err as Error).message, bad: true });
    }
  }

  const text = (key: TextKey, more: Partial<BoxProps> = {}) =>
    <Box label={PROFILE_LABELS[key]!} value={draft[key]} onChange={(v) => set({ [key]: v })} {...more} />;

  return (
    <form className="profile" onSubmit={save}>
      <header>
        <h1 tabIndex={-1}>Your profile</h1>
        <p className="lead">Fill this in once, then use it in any application. Leave out anything you'd rather type yourself.</p>
        <p className="note">This is kept only on this computer, in JobHunter's data folder, and it isn't encrypted. JobHunter never sends it anywhere.</p>
        <p className="hint">The <a href={EXTENSION_HELP} target="_blank" rel="noopener noreferrer">JobHunter browser extension<span className="sr"> (opens in your browser)</span></a> can fill in applications from this profile. <a href="/practice.html" target="_blank">Try it on a practice form<span className="sr"> (opens in your browser)</span></a>.</p>
      </header>

      <Resumes resumes={kit.resumes} onKit={onKit} onFound={(s) => { const fresh = newDetails(draft, s); setFound(fresh); return !!fresh; }} />
      {found && <Found key={JSON.stringify(found)} found={found} draft={draft} onClose={() => setFound(null)}
        onUse={(part) => { set(part); setFound(null); setNote({ text: "Details filled in. Check them, then save." }); }} />}

      <Section title="Contact details">
        <div className="grid">
          {text("first_name", { autoComplete: "given-name" })}
          {text("last_name", { autoComplete: "family-name" })}
          {text("preferred_name", { autoComplete: "nickname" })}
          {text("email", { type: "email", autoComplete: "email" })}
          {text("phone", { type: "tel", autoComplete: "tel" })}
          {text("street", { autoComplete: "street-address" })}
          {text("city", { autoComplete: "address-level2" })}
          {text("state", { autoComplete: "address-level1" })}
          {text("zip", { autoComplete: "postal-code" })}
          {text("country", { autoComplete: "country-name" })}
        </div>
      </Section>

      <Section title="Links">
        <div className="grid">
          {text("linkedin", { inputMode: "url" })}{text("github", { inputMode: "url" })}{text("website", { inputMode: "url" })}
        </div>
      </Section>

      <Section title="Common questions" hint="The first two are separate questions. Someone can truthfully answer yes to both.">
        <div className="grid">
          <Choice options={["Yes", "No"]} label={PROFILE_LABELS.work_authorized!} value={draft.work_authorized} onChange={(v) => set({ work_authorized: v })} />
          <Choice options={["Yes", "No"]} label={PROFILE_LABELS.needs_sponsorship!} value={draft.needs_sponsorship} onChange={(v) => set({ needs_sponsorship: v })} />
          {text("start_date", { placeholder: "Two weeks after an offer" })}
          {text("pay", { placeholder: "$60,000 to $70,000 a year" })}
          {text("heard_about", { placeholder: "Indeed", hint: "Where you usually find jobs. Many forms ask." })}
          <Choice options={["Yes", "No", "Maybe"]} label={PROFILE_LABELS.relocate!} value={draft.relocate} onChange={(v) => set({ relocate: v })} />
          <Choice options={["Yes", "No", "Maybe"]} label={PROFILE_LABELS.travel!} value={draft.travel} onChange={(v) => set({ travel: v })} />
        </div>
      </Section>

      <Rows title="Your own answers" hint="Answers to questions you keep seeing, such as why you want this kind of work. The extension adds the ones you ask it to remember."
        add="Add an answer" rows={draft.answers} blank={{ question: "", answer: "" }} name={(a, i) => a.question || `Answer ${i + 1}`}
        onChange={(answers) => set({ answers })}
        render={(a, edit) => <>
          <Box label="Question" value={a.question} onChange={(question) => edit({ question })} wide />
          <Box label="Answer" value={a.answer} onChange={(answer) => edit({ answer })} rows={3} wide />
        </>} />

      <Rows title="Work history" hint="Start with your most recent job. The extension uses the one you work at now for questions about your current employer." add="Add a job" rows={draft.work} blank={BLANK_WORK}
        name={(w, i) => [w.title, w.employer].filter(Boolean).join(", ") || `Job ${i + 1}`} onChange={(work) => set({ work })}
        render={(w, edit) => <>
          <Box label="Job title" value={w.title} onChange={(title) => edit({ title })} />
          <Box label="Employer" value={w.employer} onChange={(employer) => edit({ employer })} />
          <Box label="Location" value={w.location} onChange={(location) => edit({ location })} />
          <div className="pair">
            <Box label="Start" value={w.start} placeholder="06/2023" onChange={(start) => edit({ start })} />
            <Box label="End" value={w.end} placeholder={w.current ? "Present" : "08/2025"} disabled={w.current} onChange={(end) => edit({ end })} />
          </div>
          <label className="check wide"><input type="checkbox" checked={w.current} onChange={(e) => edit({ current: e.target.checked, ...(e.target.checked && { end: "" }) })} />I work here now</label>
          <Box label="What you did" value={w.description} onChange={(description) => edit({ description })} rows={5} wide />
        </>} />

      <Rows title="Education" add="Add a school" rows={draft.education} blank={BLANK_SCHOOL}
        name={(s, i) => s.school || `School ${i + 1}`} onChange={(education) => set({ education })}
        render={(s, edit) => <>
          <Box label="School" value={s.school} hint="Use the full name, as forms list it" onChange={(school) => edit({ school })} />
          <Box label="Degree" value={s.degree} onChange={(degree) => edit({ degree })} />
          <Box label="Field of study" value={s.subject} onChange={(subject) => edit({ subject })} />
          <div className="pair">
            <Box label="Start" value={s.start} placeholder="08/2019" onChange={(start) => edit({ start })} />
            <Box label="End" value={s.end} placeholder="05/2023" onChange={(end) => edit({ end })} />
          </div>
        </>} />

      <Section title="Skills and cover letter">
        <div className="grid">
          {text("skills", { rows: 3, wide: true, hint: "Include certifications, licenses and languages." })}
          {text("cover_letter", { rows: 10, wide: true })}
        </div>
      </Section>

      <Section title="Delete your profile" hint="This removes your details and every resume from JobHunter. Your list of applied jobs stays. The browser extension keeps its own copy, which you remove from the extension.">
        <ConfirmButton question="Delete your details and resumes? This can't be undone." confirm="Delete them" onConfirm={removeAll}>
          <TrashIcon />Delete my profile
        </ConfirmButton>
      </Section>

      <div className={dirty || note.text ? "savebar" : "savebar idle"}>
        <p role="status" className={note.bad ? "error" : note.saved ? "saved-note" : "hint"}>{note.saved && <CheckIcon />}{note.text || (dirty ? "You have unsaved changes" : "")}</p>
        <button type="submit" className="button primary" disabled={saving || !dirty}>Save profile</button>
      </div>
    </form>
  );
}

const BLANK_WORK: Work = { employer: "", title: "", location: "", start: "", end: "", current: false, description: "" };
const BLANK_SCHOOL: School = { school: "", degree: "", subject: "", start: "", end: "" };

function Section({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  const id = useId();
  return <section className="card" aria-labelledby={id}><h2 id={id}>{title}</h2>{hint && <p className="hint">{hint}</p>}{children}</section>;
}

interface BoxProps {
  label: string; value: string; onChange: (v: string) => void;
  type?: string; placeholder?: string; autoComplete?: string; inputMode?: HTMLAttributes<HTMLInputElement>["inputMode"];
  hint?: string; rows?: number; wide?: boolean; disabled?: boolean;
}
/** A labelled box: one line, or several when `rows` is given. */
function Box({ label, value, onChange, hint, rows, wide, type = "text", ...rest }: BoxProps) {
  const id = useId();
  const shared = { id, className: "box", value, "aria-describedby": hint ? `${id}-hint` : undefined };
  return (
    <div className={wide ? "field wide" : "field"}>
      <label htmlFor={id}>{label}</label>
      {rows ? <textarea {...shared} rows={rows} maxLength={10_000} placeholder={rest.placeholder} onChange={(e) => onChange(e.target.value)} />
        : <input {...shared} {...rest} type={type} maxLength={300} onChange={(e) => onChange(e.target.value)} />}
      {hint && <p id={`${id}-hint`} className="hint">{hint}</p>}
    </div>
  );
}

function Choice<T extends string>({ label, options, value, onChange }: { label: string; options: T[]; value: T | ""; onChange: (v: T | "") => void }) {
  return (
    <label className="field"><span className="label">{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value as T | "")}>
        <option value="">Not answered</option>{options.map((o) => <option key={o}>{o}</option>)}
      </select></label>
  );
}

interface RowsProps<T> {
  title: string; hint?: string; add: string; rows: T[]; blank: T;
  name: (row: T, i: number) => string; onChange: (rows: T[]) => void;
  render: (row: T, edit: (part: Partial<T>) => void) => ReactNode;
}
/** A list the person can add to, such as past jobs. */
function Rows<T extends object>({ title, hint, add, rows, blank, name, onChange, render }: RowsProps<T>) {
  const list = useRef<HTMLDivElement>(null);
  const added = useRef(false);
  useEffect(() => {
    if (!added.current) return;
    added.current = false;
    list.current?.querySelector<HTMLElement>("fieldset:last-of-type input")?.focus();
  }, [rows.length]);
  return (
    <Section title={title} hint={hint}>
      <div ref={list} className="rows">
        {rows.map((row, i) => (
          <fieldset key={i}>
            <legend className="sr">{name(row, i)}</legend>
            <div className="row-head"><b>{name(row, i)}</b>
              <button type="button" className="icon-button" aria-label={`Remove ${name(row, i)}`} title="Remove"
                onClick={() => onChange(rows.filter((_, n) => n !== i))}><TrashIcon /></button></div>
            <div className="grid">{render(row, (part) => onChange(rows.map((r, n) => (n === i ? { ...r, ...part } : r))))}</div>
          </fieldset>
        ))}
        <button type="button" className="button" onClick={() => { added.current = true; onChange([...rows, blank]); }}><PlusIcon />{add}</button>
      </div>
    </Section>
  );
}

function Resumes({ resumes, onKit, onFound }: { resumes: Resume[]; onKit: (kit: Kit) => void; onFound: (s: Partial<Profile>) => boolean }) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ text: string; bad?: boolean }>({ text: "" });
  const file = useRef<HTMLInputElement>(null);
  const full = resumes.length >= MAX_RESUMES;

  async function run(work: () => Promise<Kit>, done: string) {
    try { onKit(await work()); setNote({ text: done }); } catch (e) { setNote({ text: (e as Error).message, bad: true }); }
  }

  async function readAgain(r: Resume) {
    setBusy(true); setNote({ text: "" });
    try {
      const { suggested, readable } = await api.readResume(r.id);
      const fresh = onFound(suggested);
      setNote({ text: !readable ? `We couldn't read any text in ${r.name}.` : fresh ? "" : `${r.name} has nothing that isn't already in your profile.` });
    } catch (e) {
      setNote({ text: (e as Error).message, bad: true });
    } finally {
      setBusy(false);
    }
  }

  async function upload(f: File) {
    if (f.size > MAX_BYTES) return setNote({ text: "That file is over 10 MB. Save a smaller version and try again.", bad: true });
    setBusy(true); setNote({ text: "" });
    try {
      const { suggested, readable, ...kit } = await api.addResume(f);
      onKit(kit); onFound(suggested);
      setNote({ text: readable ? `Added ${f.name}` : `Added ${f.name}. We couldn't read any text in it, so fill in your details below.` });
    } catch (e) {
      setNote({ text: (e as Error).message, bad: true });
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section title="Resumes" hint="Add up to 5, as PDF or Word files of 10 MB or less. JobHunter looks for your contact details and jobs in the file, on this computer.">
      {resumes.length > 0 && (
        <ul className="files">
          {resumes.map((r) => (
            <li key={r.id}>
              <label className="check">
                <input type="radio" name="default-resume" checked={r.is_default} onChange={() => run(() => api.defaultResume(r.id), `${r.name} is now your default`)} />
                <span><b>{r.name}</b><span className="sub">{fileSize(r.size)}{r.is_default ? ", used by default" : ""}</span></span>
              </label>
              <button type="button" className="button" disabled={busy} aria-label={`Find my details in ${r.name}`} onClick={() => void readAgain(r)}>Find my details</button>
              <a className="icon-button" href={api.resumeUrl(r.id)} download aria-label={`Download ${r.name}`} title="Download"><DownloadIcon /></a>
              <button type="button" className="icon-button" aria-label={`Remove ${r.name}`} title="Remove" onClick={() => run(() => api.removeResume(r.id), `Removed ${r.name}`)}><TrashIcon /></button>
            </li>
          ))}
        </ul>
      )}
      <input ref={file} type="file" hidden accept=".pdf,.docx" onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) void upload(f); }} />
      <button type="button" className="button" disabled={busy || full} onClick={() => file.current?.click()}><UploadIcon />{busy ? "Adding" : "Add a resume"}</button>
      <p role="status" className={note.bad ? "error" : "hint"}>{note.text || (full ? "Remove a resume to add another." : "")}</p>
    </Section>
  );
}

/** Details found in a resume. Nothing is used until the person says so. */
function Found({ found, draft, onUse, onClose }: { found: Partial<Profile>; draft: Profile; onUse: (part: Partial<Profile>) => void; onClose: () => void }) {
  const keys = Object.keys(found).filter((k) => k !== "work") as TextKey[];
  const jobs = matchJobs(draft.work, found.work ?? []);
  const [chosen, setChosen] = useState<number[]>(jobs.flatMap((j, i) => (j.at < 0 || !(draft.work[j.at].end || draft.work[j.at].current) ? [i] : [])));
  const [picked, setPicked] = useState<TextKey[]>(keys.filter((k) => !draft[k])); // don't replace something already typed unless asked
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus({ preventScroll: true }); heading.current?.parentElement?.scrollIntoView({ block: "center" }); }, []);
  if (!keys.length && !jobs.length) return null;
  return (
    <section className="card found" aria-labelledby="found-heading">
      <h2 id="found-heading" ref={heading} tabIndex={-1}>We found these details</h2>
      <p className="hint">Check them against your resume. Untick anything that's wrong.</p>
      <ul>
        {keys.map((k) => (
          <li key={k}><label className="check">
            <input type="checkbox" checked={picked.includes(k)} onChange={() => setPicked((p) => (p.includes(k) ? p.filter((x) => x !== k) : [...p, k]))} />
            <span><span className="hint">{PROFILE_LABELS[k]}</span> <b>{found[k] as string}</b>{draft[k] && <span className="sub">Replaces {draft[k]}</span>}</span>
          </label></li>
        ))}
        {jobs.map(({ job, at }, i) => (
          <li key={`job-${i}`}><label className="check">
            <input type="checkbox" checked={chosen.includes(i)} onChange={() => setChosen((c) => (c.includes(i) ? c.filter((x) => x !== i) : [...c, i]))} />
            <span><span className="hint">{job.current ? "Current job" : "Past job"}</span> <b>{[job.title, job.employer].filter(Boolean).join(", ")}</b>
              <span className="sub">{[job.location, jobDates(job)].filter(Boolean).join(", ")}</span>
              {at >= 0 && <span className="sub">Updates your saved job, which says {jobDates(draft.work[at]) || "no dates"}</span>}</span>
          </label></li>
        ))}
      </ul>
      <div className="buttons">
        <button type="button" className="button primary" disabled={!picked.length && !chosen.length} onClick={() => onUse({ ...Object.fromEntries(picked.map((k) => [k, found[k]])),
          ...(chosen.length && { work: addJobs(draft.work, chosen.map((i) => jobs[i])) }) })}>Fill in these details</button>
        <button type="button" className="button" onClick={onClose}>Skip</button>
      </div>
    </section>
  );
}
