# JobHunter

JobHunter searches several job sites at once and keeps the jobs that fit the roles you're after. It works out how senior each job is, removes duplicates, and saves only the new ones to a dated spreadsheet file (CSV) and, if you set one up, a Google Sheet where you can track what you've applied to.

You can use it two ways: as an app in your browser, where you search for any job title, or as a command that checks your own list of roles.

It reads public listings without logging in to any job site. It helps you apply by keeping your answers ready to copy, but it never fills in or submits an application. You always do that yourself.

**Before you use it:** job sites' terms generally don't allow automated searching. Indeed's and LinkedIn's terms prohibit it, and an older version of Glassdoor's did too. The likeliest result is that a site blocks your searches for a while. Read the terms of the sites you search and decide for yourself. [docs/auto-apply-research.md](docs/auto-apply-research.md) has quotes and links.

## Status

| Phase | Status |
|---|---|
| 1. Search job sites and save to CSV | Done |
| 2. Settings file, categories, filters, duplicate removal | Done |
| 3. Google Sheet with a tab per category and an Applied column | Built, not yet tried on a live sheet |
| 4. Job level and experience needed | Done |
| 4. Salary compared with the local average | Planned |
| 5. Daily scheduling | Planned |
| Browser app: search, download, profile and applied jobs | Done |
| Browser app: employer forms inside the app | Trial. Forms load, but sending one is untested |

## Setup

You need [Python](https://www.python.org/downloads/) (built and tested on 3.13) and Git. These commands are for Windows PowerShell:

```powershell
git clone https://github.com/CooperWisener/JobHunter.git
cd JobHunter
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On macOS or Linux, use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

No accounts or keys are needed to save results to a CSV file. To use a Google Sheet as well, follow the next section.

## Using the app

```powershell
.\.venv\Scripts\python.exe app.py
```

It opens in your browser at http://127.0.0.1:8765. Keep the PowerShell window open while you use it, and press Ctrl+C to stop.

- **Search** up to 5 job titles and 5 cities at once. Save a search to run it again later.
- **Look through the results.** Filter them by words or level, sort by any column, and click a job for the full description.
- **Download** the list as an Excel or CSV file. The Excel file can also be imported into Google Sheets.

### Applying to jobs

1. Open **Profile** and fill in what applications usually ask for: contact details, work history, education and common answers. You can add up to 5 resumes. JobHunter looks for your name, email, phone and links in a resume, and you choose what to keep.
2. Open a job and choose **Apply**. The listing opens in a new tab, and your answers appear in the app with a Copy button beside each one.
3. When you've sent the application, choose **Yes, mark as applied**. The job is added to **Applications** with the date and your notes, and shows Applied = Y in downloads.

**Forms inside the app (trial).** Some employers use Greenhouse, Lever, Ashby, Workable or JazzHR and allow their form to be shown inside other pages. For those jobs, the employer's own form opens beside your answers. This worked for about 5% of the listings in one large search. We haven't confirmed that sending an application this way works, so look for the employer's confirmation. If you don't get one, use **Open in a new tab instead**.

### Your personal details

- Your profile, resumes and applications are stored only on your computer, in `data/app.db` and `data/resumes/`. Git ignores that folder.
- They aren't encrypted, so anyone who can use your computer account can read them.
- JobHunter doesn't send them anywhere. When you type into an employer's form, that goes to the employer, not to JobHunter.
- There's no place for your Social Security number, birth date, bank details or passwords. Don't add them to notes or answers.
- **Delete my profile** on the Profile page removes your details and resumes. Your list of applications stays until you remove its entries.

## Connecting a Google Sheet (optional)

JobHunter signs in to Google as a "service account", a separate robot login that can only open sheets you share with it.

1. Go to the [Google Cloud Console](https://console.cloud.google.com) and create a project.
2. Search for **Google Sheets API** and click **Enable**.
3. Search for **Service Accounts** and create one. It doesn't need any roles.
4. Open the service account, go to **Keys**, then **Add key > Create new key > JSON**. Save the downloaded file outside this folder. Treat it like a password.
5. Create a blank Google Sheet. Click **Share**, and add the service account's email address as an **Editor**. The address ends in `.iam.gserviceaccount.com`.
6. Copy `.env.example` to `.env` and fill in `GOOGLE_SA_KEY_PATH` (where you saved the key) and `SHEET_ID` (the sheet's web address).

To add jobs you've already saved to a CSV:

```powershell
.\.venv\Scripts\python.exe run.py --from-csv output/jobs-YYYY-MM-DD.csv
```

From then on, every normal run updates the sheet too.

### Using the sheet

- Each category has its own tab, with the newest jobs first.
- Set **Applied** to Y when you apply. JobHunter never changes it on a job that's already there.
- You can add your own columns to the right of the last one. They stay with their jobs. The last one, Job ID, is hidden, and JobHunter needs it.
- Don't rename, move or insert columns among the original ones. If the header row changes, JobHunter leaves that tab alone and says so.
- Jobs move to the **Archive** tab 30 days after they were collected, unless Applied is Y. Change this with `archive_after_days` in `config.yaml`.
- Market Average and Salary Comparison are empty for now. A later phase fills them in.

## Running the command

The command searches for the roles in `config.yaml` and lists only jobs it hasn't shown you before.

```powershell
.\.venv\Scripts\python.exe run.py
```

A full run takes roughly 10 to 15 minutes, because it pauses between searches to avoid being blocked. Results go to `output/jobs-YYYY-MM-DD.csv`.

| Option | What it does |
|---|---|
| `--only "Data Analyst"` | Searches just that category. Repeat it for more than one. |
| `--days 30` | Looks back 30 days for this run, for example after a gap. |
| `--dry-run` | Doesn't update the Google Sheet or remember the jobs it found, so a later run will list them again. |
| `--no-sheet` | Saves to CSV only, even if a Google Sheet is set up. |
| `--from-csv FILE` | Skips searching and adds a saved CSV to the Google Sheet. |
| `--full-description` | Saves whole job descriptions instead of the first 300 characters. |
| `--csv path/to/file.csv` | Saves the results somewhere else. |

The first run looks back 14 days, and later runs look back 7.

## What you get

Each row in the CSV is one job. The main columns are:

| Column | Meaning |
|---|---|
| `category` | The best-matching category from your settings |
| `title`, `company`, `location` | As posted, with remote jobs shown as "Remote" |
| `level` | How senior the job is (see below) |
| `experience_needed` | For example "2-4 years", or "Not listed" |
| `level_basis` | Why it got that level, for example "Description: 2+ years" |
| `date_posted`, `date_collected` | When it was posted, and when JobHunter found it |
| `min_amount`, `max_amount`, `interval` | Pay, when listed |
| `apply_url` | The company's own page when known, otherwise the job site's page |

## How job levels work

Job sites rarely state a level, so JobHunter reads the title and description. It uses the strongest evidence it finds, in this order:

1. A clear title, such as "Junior" or "Senior"
2. Required years of experience: up to 2 is Entry, 3 to 5 is Mid, 6 or more is Senior. Ranges use the low end, so "2-4 years" is Entry.
3. Wording such as "entry-level role" or "recent graduates"
4. Weaker title signs, such as "Analyst II" or "Associate"
5. LinkedIn's seniority tag
6. Clues such as "high school diploma" or high starting pay, which only ever give "Likely entry" or "Likely experienced"

If none of these apply, the level is "Unclear". By default, JobHunter keeps Entry, Likely entry and Unclear jobs. These are rules of thumb, so check `level_basis` if a level looks wrong.

## Changing the settings

The command's settings are in `config.yaml`, with comments explaining each setting. You don't need to touch the code. The most useful ones are:

| Setting | What it controls |
|---|---|
| `locations` | Cities to search, and how far around them |
| `remote` | `"yes"`, `"no"` or `"only"` |
| `levels` | Which job levels to keep |
| `entry_max_years`, `senior_min_years` | The cutoffs for Entry and Senior |
| `exclude_title_keywords` | Titles to skip, such as "senior" or "manager" |
| `min_category_score` | How closely a title must match a category |
| `archive_after_days` | When old jobs move to the Archive tab |
| `target_companies` | Companies to check directly through Greenhouse, Lever or Ashby |

### Adding a category

Add a block under `categories:` in `config.yaml`:

```yaml
  - tab: Project Coordinator
    enabled: true
    search_terms:
      - Project Coordinator
    include_keywords:        # title words and their points
      project coordinator: 4
      coordinator: 2
      project: 2
    exclude_keywords: [construction]
```

A title's points are added up, and the job goes to the category with the highest score. It needs at least `min_category_score` points (4 by default) to be kept.

Any general setting can be changed for one category by adding `overrides:` to its block:

```yaml
    overrides:
      posted_within_days: 14
```

## Known limits

- **LinkedIn blocks automated searches quickly.** JobHunter waits and retries once, then skips LinkedIn for the rest of the run. The other sites carry on.
- **ZipRecruiter and Google Jobs are off** because their searches currently don't work.
- **Direct company links mostly come from Indeed.** LinkedIn and Glassdoor usually link to their own pages.

Each run writes a log to `logs/` with the number of jobs found, what was dropped and why, and any site errors.

## Starting over

JobHunter remembers the jobs it has shown you in `data/state.db`. To start fresh, rename or move that file. The next run then counts as a first run.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

To change the browser app's page, you also need [Node.js](https://nodejs.org). Run `npm install`, `npm test` and `npm run build` in the `web` folder. The built page is included, so you don't need Node just to use the app.

The tests don't use the internet. Some of them read `config.yaml`, so changing your keywords or levels can make them fail.

## How the code is organized

| File | Job |
|---|---|
| `run.py` | Starts a run and saves the CSV |
| `app.py` | Starts the browser app |
| `config.yaml` | Your settings for the command |
| `jobhunter/sources/` | Searches the job sites and company job boards |
| `jobhunter/categorize.py` | Picks the category |
| `jobhunter/levels.py`, `jobhunter/experience.py` | Work out the level and the years needed |
| `jobhunter/filters.py` | Drops jobs that don't fit |
| `jobhunter/dedupe.py` | Removes duplicates and remembers past jobs |
| `jobhunter/sheets.py`, `jobhunter/salary.py` | Update the Google Sheet and show pay per year |
| `jobhunter/pipeline.py` | Runs the command's steps in order |
| `jobhunter/search.py`, `jobhunter/matching.py` | Run the app's searches and match job titles |
| `jobhunter/app/` | The app's server, downloads, profile, applications and employer forms |
| `web/` | The app's page |

Built with [JobSpy](https://github.com/speedyapply/JobSpy).
