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
  pay: string;
  pay_sort: number | null;
  date_posted: string | null;
  date_collected: string | null;
  source: string;
  description: string;
  link: string;
}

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
