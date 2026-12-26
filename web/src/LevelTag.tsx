const TONE: Record<string, string> = { Entry: "good", "Likely entry": "good", Mid: "mid", "Likely experienced": "high", Senior: "high" };

export const LevelTag = ({ level }: { level: string }) => <span className={`tag ${TONE[level] ?? "none"}`}>{level === "Unclear" ? "Level not stated" : level}</span>;
