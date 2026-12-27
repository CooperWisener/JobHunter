# JobHunter

JobHunter is a job search app for Windows and Mac that runs on your own computer. Search several job sites at once for any job title. It shows the jobs that match, works out how senior each one is, removes duplicates, and lets you download the list as an Excel or CSV file. It also keeps track of the jobs you've applied to, including ones you bring in from your own spreadsheet.

It reads public listings without logging in to any job site. It helps you apply by keeping your answers ready to copy, and an optional browser extension can fill in many forms. It never submits an application. You always do that yourself.

**Before you use it:** job sites' terms generally don't allow automated searching. Indeed's and LinkedIn's terms prohibit it, and an older version of Glassdoor's did too. The likeliest result is that a site blocks your searches for a while. Read the terms of the sites you search and decide for yourself. [docs/auto-apply-research.md](docs/auto-apply-research.md) has quotes and links.

## Download

| For | Download |
|---|---|
| Windows | [JobHunter-Setup.exe](https://github.com/CooperWisener/JobHunter/releases/latest/download/JobHunter-Setup.exe) |
| Mac with an Apple chip (M1 or later) | [JobHunter-Mac-Apple-Silicon.dmg](https://github.com/CooperWisener/JobHunter/releases/latest/download/JobHunter-Mac-Apple-Silicon.dmg) |
| Mac with an Intel chip | [JobHunter-Mac-Intel.dmg](https://github.com/CooperWisener/JobHunter/releases/latest/download/JobHunter-Mac-Intel.dmg) |
| [Browser extension](#the-browser-extension) (optional) | [JobHunter-Extension.zip](https://github.com/CooperWisener/JobHunter/releases/latest/download/JobHunter-Extension.zip) |

These links always get the newest version. Older ones are on the [Releases page](https://github.com/CooperWisener/JobHunter/releases). You don't need Python, an account or any keys.

The app isn't signed, because that takes a paid certificate, so your computer will warn you the first time:

- **Windows:** at "Windows protected your PC", click **More info**, then **Run anyway**.
- **Mac:** open the disk image and drag JobHunter to Applications. Open it once and close the warning. Then go to **System Settings > Privacy & Security**, scroll down, click **Open Anyway** next to JobHunter, and confirm.

Open JobHunter like any other app. It has its own window, and closing the window stops it. Job listings open in your browser. On an older Windows 10 computer without [Microsoft Edge WebView2](https://developer.microsoft.com/microsoft-edge/webview2/), JobHunter opens in your browser instead, with a **Quit** button at the top.

**To update,** download the newest version and install it over the old one. On a Mac, close JobHunter first. If you use the browser extension, update that too. JobHunter doesn't check for updates. The start page shows which version you have. Your profile, applications and searches are kept, even if you remove the app.

## Run it from the source code

Use this if you want to change the code. You need [Python](https://www.python.org/downloads/) (built and tested on 3.13) and Git. These commands are for Windows PowerShell:

```powershell
git clone https://github.com/CooperWisener/JobHunter.git
cd JobHunter
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On macOS or Linux, use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

Then start it:

```powershell
.\.venv\Scripts\python.exe app.py
```

JobHunter opens in its own window. Close it to stop. On Linux it opens in your browser unless [pywebview's extra packages](https://pywebview.flowrl.com/guide/installation.html) are installed.

This copy and the downloaded app keep separate details. To move yours to the downloaded app, close both and copy the `data` folder into the downloaded app's folder ([where it is](#your-personal-details)).

## Using the app

- **Search** up to 5 job titles and 5 cities at once. Save a search to run it again later.
- **Choose what to include:** job level, remote or not, pay, job type, posting date, and words to leave out.
- **Look through the results.** Filter them by words or level, sort by any column, and click a job for the full description.
- **Skip jobs that require a master's or doctorate.** JobHunter looks for the degree in each description and hides these unless your profile lists a graduate degree. Untick **Hide … that require a master's or doctorate** to see them. Jobs that only prefer one, or accept a bachelor's or experience instead, stay in view. It only acts on clear wording, so some will slip through.
- **Flag jobs that aren't a fit.** Open one and choose **Not interested** or **Not qualified**. It leaves your results and downloads, and stays out of later searches, even if another site lists it. To put one back, choose **View … you flagged** above the results.
- **Download** the list as an Excel or CSV file. The Excel file can also be imported into Google Sheets.

### Applying to jobs

1. Open **Profile** and fill in what applications usually ask for: contact details, work history, education and common answers. You can add up to 5 resumes. JobHunter looks for your name, email, phone, links and jobs in a resume, including which job is current, and you choose what to keep. Check the jobs carefully, because resumes are laid out in many ways. For a resume you've already added, choose **Find my details**.
2. Open a job and choose **Apply**. The listing opens in your browser, and your answers appear in the app with a Copy button beside each one. The [browser extension](#the-browser-extension) can fill in many forms for you.
3. When you've sent the application, choose **Yes, mark as applied**. If you applied some other way, open the job and choose **Mark as applied** instead. The job is added to **Applications** with the date and your notes, and shows Applied = Y in downloads.

### Bringing in jobs you've already applied to

If you keep track of applications in a spreadsheet, open **Applications** and choose **Import from a file**. It takes CSV and Excel (`.xlsx`) files up to 10 MB, and reads the first 5,000 rows. For a Google Sheet, download it as either one first. If an Excel file has several sheets, JobHunter reads the one that looks most like a list of applications.

1. JobHunter works out which column is which from its name and what's in it, so the layout doesn't matter. Change any it got wrong.
2. Check the list. Jobs your file says you haven't applied to yet start unticked. Other columns, such as salary or status, are kept in the notes. Columns that look like passwords or personal questions are left out.
3. Choose **Import**. Jobs already in your list aren't added twice, and **Undo import** takes the new ones back out. Undo is offered until you leave the page. After that, remove jobs one at a time.

Imported jobs are matched to the listings in your saved results and later searches:

- **Applied:** the link is the same, or the title, company and location are. If a match is wrong, open the job and choose **That was a different job**. The imported entry and its notes are kept.
- **A yellow caution sign, "May have applied":** it looks like a job on your list, but something is missing or worded differently. Open the job to say whether it's the same one. Downloads show Applied = Maybe.

### The browser extension

The JobHunter extension fills in application forms from your profile, in Chrome, Edge and Firefox. It's optional.

**Install it**

Download [JobHunter-Extension.zip](https://github.com/CooperWisener/JobHunter/releases/latest/download/JobHunter-Extension.zip) and unzip it to a folder you'll keep. If you have the source code, use its `extension` folder instead.

- **Chrome or Edge:** open `chrome://extensions` (or `edge://extensions`), turn on **Developer mode**, click **Load unpacked**, and choose that folder. To update, replace the files in it with the new ones and click the reload arrow on JobHunter's card.
- **Firefox:** open `about:debugging#/runtime/this-firefox`, click **Load Temporary Add-on**, and choose `manifest.json` in that folder. Firefox removes it when you close the browser, so you'll need to load it again. Keeping it installed needs a copy signed by Mozilla, which takes a free Mozilla account ([how signing works](https://extensionworkshop.com/documentation/publish/signing-and-distribution-overview/)).

**Use it**

1. Open JobHunter, click the extension in your browser, then **Copy my profile**. You do this once. Later changes are picked up whenever JobHunter is open. If it's closed, the extension holds remembered answers until next time.
2. On an application page, click the extension, then **Fill this page**. To try it safely first, open JobHunter, then open http://127.0.0.1:8765/practice.html in your browser.
3. A small checkbox appears beside each field. It's ticked while the field is full, whether the extension or you filled it, and empty while it isn't. The extension also lists what it filled in and what needs you.
4. Answer the rest by hand. To have an answer filled in next time, click the extension, then **Remember my answers**, before you submit. Choose which ones to save. They're added to your profile under **Your own answers**, where you can edit or remove them.
5. Check everything and submit it yourself. If the job is still open in JobHunter, the extension also offers **Mark as applied**.

**What to expect**

- It was built for Greenhouse, Lever, Ashby, Workable and JazzHR forms. It can try other sites, with mixed results. Workday isn't supported yet.
- It stays off on LinkedIn, Indeed, Glassdoor and GovernmentJobs.com, because their terms ban this or probably do. Other employers' terms are mostly unclear.
- It never submits a form or changes a box that already has something in it. The only checkbox it ticks is "I currently work here", for a job your profile marks as current. It leaves questions about age, race, gender, disability, veteran status, criminal history and legal agreements to you.
- It searches drop-down lists, such as school, degree and city, and picks an entry only when it clearly means the same thing. To do that, it types your answer into the site's own search box. Write your school's full name in your profile, because some short forms can't be matched.
- When a question is worded in a way that could make a saved answer untrue, it leaves the box for you.
- **Remember my answers** saves nothing until you choose. Answers that may only fit one job, or that differ from your profile, start unticked. It never offers checkboxes, agreements, personal questions or anything that looks like a Social Security number. A remembered answer is used only when a form asks the question in the same words.
- **Some sites receive your resume as soon as it's attached, before you submit.** Choose **Don't attach a resume** if you're only looking.
- It gets your details straight from JobHunter on your own computer. Websites can't ask JobHunter for them.
- It keeps its own unencrypted copy of your profile and resumes in your browser. **Remove my details from this extension** deletes it, along with any remembered answers JobHunter hasn't picked up yet.

### Your personal details

- Your profile, resumes and applications are stored only on your computer, in a `data` folder:
  - **Windows:** `%LOCALAPPDATA%\JobHunter\data`
  - **Mac:** `~/Library/Application Support/JobHunter/data`
  - **Source code:** `data` in the project folder, which Git ignores
- They aren't encrypted, so anyone who can use your computer account can read them.
- JobHunter doesn't send them anywhere. The browser extension puts them into a form only when you click **Fill this page**, and that site can then see them.
- A spreadsheet you import is read on your computer. JobHunter saves the jobs you choose, not the file.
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
- **Import can misread a file.** Check the preview before you import. Dates such as 3/4/2026 are read month first, unless another date in that column shows the day comes first.
- **Matching isn't perfect.** The same job under a very different title or company name won't be noticed, and two openings with the same title, company and location look like one.
- **The extension can break when a site changes its form.** Always check what it filled in.

Each time the app starts, it writes a log to the `logs` folder, beside `data`, with its searches and any site errors.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

The tests don't use the internet. The extension's tests need [Node.js](https://nodejs.org): `node --test tests/extension/match.test.mjs`.

To change the page itself, you also need [Node.js](https://nodejs.org). Run `npm install`, `npm test` and `npm run build` in the `web` folder. `python app.py --no-window` runs only the server, which `npm run dev` needs. The built page is included, so you don't need Node just to use the app.

## Releases

Every merge into `main` makes a new release. [The workflow](.github/workflows/release.yml) runs the tests, builds the Windows and Mac apps and the extension, tries out the apps, and publishes them with the next version number. If anything fails, nothing is published and the links above keep getting the last good version. Pull requests go through the same steps without publishing. Changes to documents alone don't make a release.

To build the app for the computer you're on:

```powershell
.\.venv\Scripts\python.exe -m pip install -r installer/requirements.txt
.\.venv\Scripts\pyinstaller.exe --noconfirm installer/jobhunter.spec
```

## How the code is organized

| File | Job |
|---|---|
| `app.py` | Opens the app from the source code |
| `jobhunter/desktop.py` | Shows the window, and starts and stops the server |
| `installer/` | Builds the downloads |
| `jobhunter/app/` | The app's server, downloads, profile and applications |
| `jobhunter/app/importer.py`, `jobhunter/app/applied.py` | Read a file of applications, and match them to listings |
| `jobhunter/search.py` | Runs a search from start to finish |
| `jobhunter/matching.py` | Scores how close a job title is to the one you searched for |
| `jobhunter/sources/` | Searches the job sites |
| `jobhunter/levels.py`, `jobhunter/experience.py` | Work out the level and the years needed |
| `jobhunter/filters.py` | Drops jobs that don't fit |
| `jobhunter/dedupe.py` | Removes duplicates |
| `jobhunter/salary.py` | Shows pay per year |
| `web/` | The app's page |
| `extension/` | The browser extension. `match.js` decides which answer fits a question |

Built with [JobSpy](https://github.com/speedyapply/JobSpy).
