import { useEffect, useRef, useState, type ReactNode } from "react";

interface Props { children: ReactNode; question: string; confirm: string; onConfirm: () => void }

/** A button for something that can't be undone: the first click asks, the second one does it. */
export function ConfirmButton({ children, question, confirm, onConfirm }: Props) {
  const [asking, setAsking] = useState(false);
  const first = useRef<HTMLButtonElement>(null);
  const keep = useRef<HTMLButtonElement>(null);
  const wasAsking = useRef(false);

  useEffect(() => {
    if (asking) keep.current?.focus(); else if (wasAsking.current) first.current?.focus();
    wasAsking.current = asking;
  }, [asking]);

  if (!asking) return <button ref={first} type="button" className="button danger" onClick={() => setAsking(true)}>{children}</button>;
  return (
    <div className="confirm" role="group" aria-label={question}>
      <p>{question}</p>
      <button type="button" className="button danger" onClick={() => { setAsking(false); onConfirm(); }}>{confirm}</button>
      <button ref={keep} type="button" className="button" onClick={() => setAsking(false)}>Cancel</button>
    </div>
  );
}
