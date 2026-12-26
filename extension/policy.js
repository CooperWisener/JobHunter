// Where the extension may work. See docs/auto-apply-research.md for the terms behind these choices.
globalThis.JobHunterPolicy = (() => {
  const FORM_SITES = ["greenhouse.io", "lever.co", "jobs.ashbyhq.com", "apply.workable.com", "applytojob.com"];
  const BLOCKED = {
    "linkedin.com": "LinkedIn bans extensions that change or automate its pages, and it can restrict your account.",
    "indeed.com": "Indeed bans automating its application pages.",
    "glassdoor.com": "Glassdoor's terms likely ban automating its pages.",
    "governmentjobs.com": "GovernmentJobs.com bans automating its application pages.",
    "my.greenhouse.io": "MyGreenhouse accounts have their own autofill, and their terms ban automating it.",
    "myworkdayjobs.com": "Workday applications aren't supported yet.",
    "myworkdaysite.com": "Workday applications aren't supported yet.",
  };
  const on = (host, site) => host === site || host.endsWith("." + site);

  /** Why the extension stays off on this page, or "" if it may be used. */
  function blocked(url) {
    let u;
    try { u = new URL(url); } catch { return "Open a job application, then click Fill this page."; }
    if (!/^https?:$/.test(u.protocol)) return "Open a job application, then click Fill this page.";
    const site = Object.keys(BLOCKED).find((s) => on(u.hostname, s));
    return site ? `${BLOCKED[site]} Copy your answers from JobHunter instead.` : "";
  }

  const isFormSite = (url) => { try { const { hostname } = new URL(url); return FORM_SITES.some((s) => on(hostname, s)); } catch { return false; } };
  return { blocked, isFormSite };
})();
