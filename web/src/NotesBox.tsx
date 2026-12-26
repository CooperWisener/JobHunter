import { useEffect, useId, useRef, useState } from "react";

/** Notes on an application. They save when you leave the box, or when it closes. */
export function NotesBox({ value, onSave }: { value: string; onSave: (notes: string) => Promise<void> }) {
  const id = useId();
  const [text, setText] = useState(value);
  const [status, setStatus] = useState<{ text: string; bad?: boolean }>({ text: "" });
  const latest = useRef({ text, saved: value, onSave });
  latest.current.text = text;
  latest.current.onSave = onSave;

  useEffect(() => () => {
    const { text, saved, onSave } = latest.current;
    if (text !== saved) void onSave(text).catch(() => {});
  }, []);

  async function save() {
    if (text === latest.current.saved) return;
    try {
      await onSave(text);
      latest.current.saved = text;
      setStatus({ text: "Notes saved" });
    } catch (e) {
      setStatus({ text: (e as Error).message, bad: true });
    }
  }

  return (
    <div className="field">
      <label htmlFor={id}>Notes</label>
      <textarea id={id} className="box" rows={2} maxLength={10_000} value={text} placeholder="Contact names, follow-up dates, which resume you sent"
        onChange={(e) => { setText(e.target.value); setStatus({ text: "" }); }} onBlur={save} />
      <p role="status" className={status.bad ? "error" : "hint"}>{status.text || "Notes save when you leave the box."}</p>
    </div>
  );
}
