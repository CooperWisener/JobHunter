import { useEffect, useRef, useState } from "react";
import { CheckIcon, CopyIcon } from "./icons";

interface Props {
  label: string; value: string;
  /** What to copy, if it isn't what's shown. */
  copy?: string;
  action?: string;
  show?: boolean;
}
/** One saved answer with a button that copies it. */
export function CopyRow({ label, value, copy: copied = value, action = "Copy", show = true }: Props) {
  const [state, setState] = useState<"" | "copied" | "failed">("");
  const text = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (state !== "copied") return;
    const t = setTimeout(() => setState(""), 2000);
    return () => clearTimeout(t);
  }, [state]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(copied);
      setState("copied");
    } catch {
      setState("failed");
    }
  }

  // The browser refused, so make copying by hand easy.
  useEffect(() => { if (state === "failed" && text.current) getSelection()?.selectAllChildren(text.current); }, [state]);

  return (
    <div className="copy-row">
      <div>
        {show && <span className="hint">{label}</span>}
        <span ref={text} className="copy-text">{state === "failed" ? copied : value}</span>
        {state === "failed" && <span className="error">Couldn't copy. Press Ctrl+C to copy the selected text.</span>}
      </div>
      <button type="button" className="button" aria-label={`${action} ${label}`} onClick={copy}>{state === "copied" ? <CheckIcon /> : <CopyIcon />}{state === "copied" ? "Copied" : action}</button>
      <span className="sr" role="status">{state === "copied" ? `${label} copied` : ""}</span>
    </div>
  );
}
