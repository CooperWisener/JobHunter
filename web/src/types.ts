export type Level = "entry" | "mid" | "senior";
export type Site = "indeed" | "glassdoor" | "linkedin";

/** Same fields as SearchRequest in jobhunter/search.py. */
export interface SearchForm {
  titles: string[];
  cities: string[];
  radius: number;
  remote: "yes" | "no" | "only";
  levels: Level[];
  include_unclear: boolean;
  posted_within_days: number;
  job_type: "fulltime" | "parttime" | "contract" | "temporary" | "internship" | null;
  min_salary: number | null;
  exclude_words: string[];
  sites: Site[];
  closeness: "close" | "similar" | "broad";
  results_per_search: number;
}

export interface Job {
  id: string;
  match: number;
  title: string;
  searched_title: string;
  company: string;
  location: string;
  level: string;
  level_reason: string;
  experience: string;
  degree: "" | "Bachelor's" | "Master's" | "Doctorate"; // the least that's clearly required
  degree_quote: string;
  pay: string;
  pay_sort: number | null;
  date_posted: string | null;
  date_collected: string | null;
  source: string;
  description: string;
  link: string;
  application: (Pick<Application, "id" | "applied_on" | "notes"> & { imported: boolean }) | null;
  /** An application that might be for this job, when it can't be told for sure. */
  maybe: Pick<Application, "id" | "title" | "company" | "location" | "applied_on"> | null;
  flag: { id: string; reason: FlagReason; flagged_on: string } | null;
}

export type FlagReason = "not_interested" | "not_qualified";

export interface Summary {
  id: string;
  request: SearchForm;
  finished_at: string;
  status: "done" | "cancelled";
  count: number;
  found: number;
  searched: string[];
  hidden: Record<string, number>;
  problems: Record<string, string>;
}

export interface Finished extends Summary {
  jobs: Job[];
}

export interface Running {
  id: string;
  request: SearchForm;
  status: "running" | "cancelling" | "failed";
  error?: string;
  progress: { searched: string[]; total: number; done: number; found: number; problems: Record<string, string>; waiting: Site[] };
}

export interface Saved {
  id: number;
  request: SearchForm;
}

export interface Work { employer: string; title: string; location: string; start: string; end: string; current: boolean; description: string }
export interface School { school: string; degree: string; subject: string; start: string; end: string }
export interface Answer { question: string; answer: string }

/** Same fields as Profile in jobhunter/app/profile.py. */
export interface Profile {
  first_name: string; last_name: string; preferred_name: string; email: string; phone: string;
  street: string; city: string; state: string; zip: string; country: string;
  linkedin: string; github: string; website: string; skills: string;
  work: Work[]; education: School[];
  work_authorized: "" | "Yes" | "No"; needs_sponsorship: "" | "Yes" | "No";
  start_date: string; pay: string; heard_about: string; relocate: "" | "Yes" | "No" | "Maybe"; travel: "" | "Yes" | "No" | "Maybe";
  answers: Answer[]; cover_letter: string;
}

export interface Resume { id: string; name: string; size: number; added_at: string; is_default: boolean; path: string }

export interface About { version: string; can_quit: boolean }
/** Everything needed to apply: the person's details and their resumes. */
export interface Kit { profile: Profile; resumes: Resume[] }

export interface Application {
  id: string; title: string; company: string; location: string; link: string; source: string; applied_on: string; notes: string;
}

export type ImportField = "title" | "company" | "location" | "link" | "applied_on" | "status" | "notes" | "source" | "city" | "state";
/** A CSV or Excel file of applications, as it was understood. sent is false if the file says it hasn't been applied to yet. */
export interface ReadFile {
  columns: { index: number; name: string; example: string }[];
  chosen: Record<ImportField, number | null>;
  jobs: (Omit<Application, "id"> & { sent: boolean })[];
  unread: number; private: string[]; too_many: boolean;
}
export interface ImportResult { batch: string | null; added: number; already: number; matched: number; maybe: number; applications: Application[] }

/** Ways to record what you decided about a job. Each keeps the results on screen up to date. */
export interface Tracking {
  /** Show applications changed somewhere else, such as by the browser extension. */
  reload: (next: Application[]) => Promise<void>;
  applying: (job: Job | null) => void;
  applied: (job: Job) => Promise<void>;
  /** Say whether a listing is a job already applied to, when it might be. */
  same: (job: Job, same: boolean) => Promise<void>;
  notes: (applicationId: string, notes: string) => Promise<void>;
  remove: (applicationId: string) => Promise<void>;
  flag: (job: Job, reason: FlagReason) => Promise<void>;
  unflag: (flagId: string) => Promise<void>;
}
