# JobHunter

JobHunter is a job search app that runs on your own computer and opens in your browser. Search several job sites at once for any job title. It shows the jobs that match, works out how senior each one is, removes duplicates, and lets you download the list as an Excel or CSV file.

It reads public listings without logging in to any job site. It helps you apply by keeping your answers ready to copy, but it never fills in or submits an application. You always do that yourself.

**Before you use it:** job sites' terms generally don't allow automated searching. Indeed's and LinkedIn's terms prohibit it, and an older version of Glassdoor's did too. The likeliest result is that a site blocks your searches for a while. Read the terms of the sites you search and decide for yourself. [docs/auto-apply-research.md](docs/auto-apply-research.md) has quotes and links.

## Setup

You need [Python](https://www.python.org/downloads/) (built and tested on 3.13) and Git. These commands are for Windows PowerShell:

```powershell
git clone https://github.com/CooperWisener/JobHunter.git
cd JobHunter
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On macOS or Linux, use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

You don't need any accounts or keys.

## Using the app

```powershell
.\.venv\Scripts\python.exe app.py
```

It opens in your browser at http://127.0.0.1:8765. Keep the PowerShell window open while you use it, and press Ctrl+C to stop.

- **Search** up to 5 job titles and 5 cities at once. Save a search to run it again later.
- **Choose what to include:** job level, remote or not, pay, job type, posting date, and words to leave out.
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

## How job levels work

Job sites rarely state a level, so JobHunter reads the title and description. It uses the strongest evidence it finds, in this order:

1. A clear title, such as "Junior" or "Senior"
2. Required years of experience: up to 2 is Entry, 3 to 5 is Mid, 6 or more is Senior. Ranges use the low end, so "2-4 years" is Entry.
3. Wording such as "entry-level role" or "recent graduates"
4. Weaker title signs, such as "Analyst II" or "Associate"
5. LinkedIn's seniority tag
6. Clues such as "high school diploma" or high starting pay, which only ever give "Likely entry" or "Likely experienced"

If none of these apply, the level is "Unclear". You choose which levels to see, and whether to include unclear ones. These are rules of thumb, so open a job to see why it got its level if it looks wrong.

## Known limits

- **LinkedIn blocks automated searches quickly.** JobHunter waits and retries once, then skips LinkedIn for the rest of that search. The other sites carry on. LinkedIn is off unless you turn it on.
- **Bigger searches take longer,** because every title is searched in every city, with pauses in between. The form shows an estimate.
- **Direct company links mostly come from Indeed.** LinkedIn and Glassdoor usually link to their own pages.
- **Employer forms inside the app are a trial.** They load, but sending one is untested.

Each time the app starts, it writes a log to `logs/` with its searches and any site errors.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

The tests don't use the internet.

To change the page itself, you also need [Node.js](https://nodejs.org). Run `npm install`, `npm test` and `npm run build` in the `web` folder. The built page is included, so you don't need Node just to use the app.

## How the code is organized

| File | Job |
|---|---|
| `app.py` | Starts the app |
| `jobhunter/app/` | The app's server, downloads, profile, applications and employer forms |
| `jobhunter/search.py` | Runs a search from start to finish |
| `jobhunter/matching.py` | Scores how close a job title is to the one you searched for |
| `jobhunter/sources/` | Searches the job sites |
| `jobhunter/levels.py`, `jobhunter/experience.py` | Work out the level and the years needed |
| `jobhunter/filters.py` | Drops jobs that don't fit |
| `jobhunter/dedupe.py` | Removes duplicates |
| `jobhunter/salary.py` | Shows pay per year |
| `web/` | The app's page |

Built with [JobSpy](https://github.com/speedyapply/JobSpy).
