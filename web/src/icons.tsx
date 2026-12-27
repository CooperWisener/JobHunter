import type { ReactNode } from "react";

/** One set of outline icons, all 24x24 with the same line weight. Decorative: the text beside them says what they mean. */
const icon = (paths: ReactNode) => () => (
  <svg className="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths}</svg>
);

export const SearchIcon = icon(<><circle cx="11" cy="11" r="7" /><path d="m16.5 16.5 4 4" /></>);
export const QuitIcon = icon(<path d="M12 3v9M6.3 6.8a8 8 0 1 0 11.4 0" />);
export const SunIcon = icon(<><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></>);
export const MoonIcon = icon(<path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" />);
export const CloseIcon = icon(<path d="M6 6l12 12M18 6 6 18" />);
export const SaveIcon = icon(<path d="M6 3h12a1 1 0 0 1 1 1v17l-7-4.5L5 21V4a1 1 0 0 1 1-1z" />);
export const DownloadIcon = icon(<path d="M12 3v12m-5-5 5 5 5-5M4 20h16" />);
export const HistoryIcon = icon(<><path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.1L3 9" /><path d="M3 4v5h5M12 7.5V12l3 2" /></>);
export const TrashIcon = icon(<path d="M4 7h16M9 7V4h6v3M6.5 7l1 13h9l1-13" />);
export const LinkIcon = icon(<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" />);
export const PrevIcon = icon(<path d="m15 5-7 7 7 7" />);
export const NextIcon = icon(<path d="m9 5 7 7-7 7" />);
export const PersonIcon = icon(<><circle cx="12" cy="8" r="4" /><path d="M4.5 20.5a7.5 7.5 0 0 1 15 0" /></>);
export const PlusIcon = icon(<path d="M12 5v14M5 12h14" />);
export const UploadIcon = icon(<path d="M12 15V3M7 8l5-5 5 5M4 20h16" />);
export const CopyIcon = icon(<><rect x="9" y="9" width="11" height="11" rx="2" /><path d="M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1" /></>);
export const CheckIcon = icon(<path d="m5 12.5 4.5 4.5L19 7.5" />);
export const FlagIcon = icon(<path d="M5 21V4m0 1c4-3 9 3 14 0v9c-5 3-10-3-14 0" />);
/** Always yellow with a dark mark, so it reads as a warning in light and dark mode. */
export const CautionIcon = () => (
  <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
    <path d="M12 3.5 22 20.5H2z" fill="#facc15" stroke="#a16207" strokeWidth="1.5" strokeLinejoin="round" />
    <path d="M12 9.5v5M12 17.4v.1" stroke="#422006" strokeWidth="2.2" strokeLinecap="round" />
  </svg>
);
export const ListIcon = icon(<path d="m3.5 6 1.5 1.5L8 4.5M3.5 13 5 14.5l3-3M12 6h9M12 13h9M12 20h9M4 20h3" />);
