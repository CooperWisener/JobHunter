"""Reading a list of applications from files of every shape."""
import io
from datetime import date, datetime

import pytest
from openpyxl import Workbook

from jobhunter.app.export import to_csv, to_xlsx
from jobhunter.app.importer import BadFile, read_date, read_jobs

TODAY = date(2026, 12, 27)


def read(text, **columns):
    return read_jobs(text.encode() if isinstance(text, str) else text, columns, TODAY)


def rows(text, *keys, **columns):
    return [tuple(j[k] for k in keys) for j in read(text, **columns)["jobs"]]


BASIC = ("title", "company", "location", "applied_on")
ACME = ("Data Analyst", "Acme", "Chicago, IL", "2026-12-03")

# Each of these holds the same job, written the way different people and sites write it.
SHAPES = {
    "plain": "Job Title,Company,Location,Date Applied\nData Analyst,Acme,\"Chicago, IL\",12/3/2026\nCook,Diner,\"Boise, ID\",12/4/2026",
    "linkedin": "Application Date,Contact Email,Contact Phone Number,Company Name,Job Title,Job Url,Resume Name,Question And Answers,Location\n"
                "\"12/3/26, 4:05 PM\",sam@example.com,555,Acme,Data Analyst,http://www.linkedin.com/jobs/view/4012345678,cv.pdf,\"Gender: x\",\"Chicago, IL\"",
    "camelCase": "jobTitle,companyName,jobLocation,dateApplied\nData Analyst,Acme,\"Chicago, IL\",2026-12-03T10:00:00Z",
    "snake_case": "position_name,employer_name,office_location,applied_at\nData Analyst,Acme,\"Chicago, IL\",2026-12-03 10:00",
    "vague names": "What,Who,Where,When\nData Analyst,Acme,\"Chicago, IL\",Dec 3\nNurse,Mercy,\"Reno, NV\",Dec 1",
    "typos": "Postion,Compnay,Locaton,Date Aplied\nData Analyst,Acme,\"Chicago, IL\",12/3/26\nNurse,Mercy,\"Reno, NV\",12/1/26",
    "emoji and case": "💼 ROLE,🏢 COMPANY,📍 LOCATION,📅 APPLIED\nData Analyst,Acme,\"Chicago, IL\",3 Dec 2026",
    "semicolons": "Role;Company;Location;Applied\nData Analyst;Acme;Chicago, IL;2026-12-03\nCook;Diner;Boise, ID;2026-12-04",
    "tabs": "Role\tCompany\tLocation\tApplied\nData Analyst\tAcme\tChicago, IL\tDecember 3, 2026",
    "excel sep line": "sep=;\r\nRole;Company;Location;Applied\r\nData Analyst;Acme;Chicago, IL;2026-12-03",
    "title rows first": "My Job Search 2026,,,\n,,,\nLast updated 12/20,,,\nCompany,Position,Location,Date\nAcme,Data Analyst,\"Chicago, IL\",12/3/2026",
    "city and state": "Company,Job,City,State,Applied Date\nAcme,Data Analyst,Chicago,IL,12/3/2026",
    "no names at all": "Acme,Data Analyst,\"Chicago, IL\",12/3/2026\nMercy Health,Registered Nurse,\"Reno, NV\",12/1/2026\nInitech,Software Engineer,\"Austin, TX\",11/30/2026",
    "one job per column": "Company,Acme,Diner\nJob Title,Data Analyst,Cook\nLocation,\"Chicago, IL\",\"Boise, ID\"\nDate Applied,12/3/2026,12/4/2026",
    "other dates too": "Date Posted,Company,Job Title,Location,Follow Up Date,Interview Date,Date Applied\n11/20/2026,Acme,Data Analyst,\"Chicago, IL\",12/10/2026,12/15/2026,12/3/2026",
    "hiring manager": "Hiring Manager,Manager Title,Company,Title,Location,Applied\nPat Lee,Director of Data,Acme,Data Analyst,\"Chicago, IL\",12/3/2026",
    "company details": "Company Website,Company Size,Company,Position,Location,Applied On\nhttps://acme.com,500,Acme,Data Analyst,\"Chicago, IL\",12/3/2026",
    "spanish": "Empresa,Puesto,Ubicación,Fecha\nAcme,Data Analyst,\"Chicago, IL\",2026-12-03",
    "blank first column": ",Company,Role,Location,Date Applied\n1,Acme,Data Analyst,\"Chicago, IL\",12/3/2026\n2,Diner,Cook,\"Boise, ID\",12/4/2026",
    "spreadsheet dates": "Company,Role,Location,Date Applied\nAcme,Data Analyst,\"Chicago, IL\",46359",
}


@pytest.mark.parametrize("shape", SHAPES)
def test_shapes(shape):
    assert rows(SHAPES[shape], *BASIC)[0] == ACME
    assert read(SHAPES[shape])["jobs"][0]["sent"]


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "cp1252"])
def test_encodings(encoding):
    text = "Company,Role,Location\nCafé Noël,Barista,\"Chicago, IL\"\n"
    assert rows(text.encode(encoding), "company", "title") == [("Café Noël", "Barista")]


def test_the_applied_column_can_mean_three_things():
    ticks = read("Company,Role,Applied\nAcme,Data Analyst,Yes\nMercy,Nurse,No\nDiner,Cook,\n")
    assert [j["sent"] for j in ticks["jobs"]] == [True, False, False] and ticks["chosen"]["status"] == 2
    boxes = read("Company,Role,Applied?\nAcme,Data Analyst,TRUE\nMercy,Nurse,FALSE\n")
    assert [j["sent"] for j in boxes["jobs"]] == [True, False]
    dates = read("Company,Role,Applied\nAcme,Data Analyst,12/3/2026\nMercy,Nurse,\n")
    assert dates["chosen"]["applied_on"] == 2 and [j["sent"] for j in dates["jobs"]] == [True, True]


def test_stages_say_what_was_sent_and_are_kept():
    got = read("Company,Role,Status\nA,Data Analyst,Applied\nB,Nurse,Rejected\nC,Cook,Wishlist\nD,Driver,Not applied\nE,Welder,Interview 2\nF,Baker,To apply\nG,Tutor,\n")["jobs"]
    assert [j["sent"] for j in got] == [True, True, False, False, True, False, True]
    assert [j["notes"] for j in got] == ["", "Status: Rejected", "Status: Wishlist", "Status: Not applied", "Status: Interview 2", "Status: To apply", ""]


def test_other_columns_are_kept_as_notes_but_never_passwords_or_personal_questions():
    got = read("Company,Role,Salary,Recruiter,Login,Portal Password,Gender,Notes\nAcme,Data Analyst,70k,Pat Lee,sam1,hunter2,x,Call back\n")
    assert got["jobs"][0]["notes"] == "Call back\nSalary: 70k\nRecruiter: Pat Lee"
    assert got["private"] == ["Login", "Portal Password", "Gender"]
    assert "123-45-6789" not in str(read("Company,Role,Notes\nAcme,Data Analyst,123-45-6789\n")["jobs"])


def test_turning_notes_off_leaves_every_other_column_out():
    text = "Company,Role,Salary,Notes\nAcme,Data Analyst,70k,Call back\n"
    assert rows(text, "notes", notes=None) == [("",)]


def test_links_wherever_they_are():
    url = "https://jobs.lever.co/acme-labs/1b2c3d4e-0000-4000-8000-000000000000"
    assert rows(f"Company,Role,Link\nAcme,Data Analyst,{url}", "link") == [(url,)]
    assert rows(f"Company,Role\nAcme,\"=HYPERLINK(\"\"{url}\"\",\"\"Data Analyst\"\")\"", "title", "link") == [("Data Analyst", url)]
    assert rows(f"Company,Role\nAcme,[Data Analyst]({url})", "title", "link") == [("Data Analyst", url)]
    assert rows("Company,Role,Job Posting\nAcme,Data Analyst,linkedin.com/jobs/view/4012345678", "link", "source") == [("https://linkedin.com/jobs/view/4012345678", "LinkedIn")]
    assert rows(f"Role,Link\nData Analyst,{url}", "company") == [("Acme Labs",)]
    assert rows("Company,Role,Company Website\nAcme,Data Analyst,https://acme.com/careers", "link") == [("",)]
    assert rows("Company,Role,Link\nAcme,Data Analyst,javascript:alert(1)", "link") == [("",)]


def test_job_and_company_in_one_column():
    assert rows("Job,Date Applied\nData Analyst at Acme,12/3/2026\nMercy Health - Registered Nurse,12/1/2026", "title", "company") == [
        ("Data Analyst", "Acme"), ("Registered Nurse", "Mercy Health")]


def test_headings_blank_lines_and_repeated_names_are_skipped():
    got = read("Company,Role,Date\nDecember,,\nAcme,Data Analyst,12/3\n,,\nCompany,Role,Date\nMercy,Nurse,12/1\n")
    assert [j["company"] for j in got["jobs"]] == ["Acme", "Mercy"]


def test_a_job_without_a_title_is_still_an_application():
    assert rows("Company,Date Applied\nAcme,12/3/2026\nMercy,12/1/2026", "title", "company") == [("", "Acme"), ("", "Mercy")]


def test_the_persons_choice_wins():
    text = "Employer,Role,Client\nAcme,Data Analyst,Diner\nMercy,Nurse,Cafe\n"
    assert rows(text, "company", company=2) == [("Diner",), ("Cafe",)]
    assert read(text, title=None)["chosen"]["title"] is None
    assert read(text, title=99, nonsense=1)["chosen"]["title"] == 1


@pytest.mark.parametrize("text,day", [
    ("2026-12-03", "2026-12-03"), ("12/3/26", "2026-12-03"), ("12-3-2026", "2026-12-03"), ("03.12.2026", "2026-03-12"), ("Dec 3rd, 2026", "2026-12-03"),
    ("Thursday, December 3, 2026", "2026-12-03"), ("3-Dec-26", "2026-12-03"), ("20261203", "2026-12-03"), ("Dec 30", "2025-12-30"), ("12/30", "2025-12-30"),
    ("2 weeks ago", "2026-12-13"), ("yesterday", "2026-12-26"), ("December 3, 2026 10:15 AM", "2026-12-03"), ("Thu Dec 3 2026", "2026-12-03"),
])
def test_dates(text, day):
    assert read_date(text, today=TODAY).isoformat() == day


@pytest.mark.parametrize("text", ["", "3.5", "70000", "N/A", "13/45/2026", "Feb 30 2026", "call 312-555-0142", "Data Analyst II"])
def test_not_dates(text):
    assert read_date(text, today=TODAY) is None


def test_day_first_is_worked_out_from_the_whole_column():
    assert rows("Company,Role,Date Applied\nA,Cook,03/12/2026\nB,Nurse,25/11/2026", "applied_on") == [("2026-12-03",), ("2026-11-25",)]


def test_excel_files():
    book = Workbook()
    book.active.title = "Budget"
    book.active.append(["Rent", 1200])
    ws = book.create_sheet("Jobs")
    ws.append(["Tracker"])
    ws.append(["Company", "Role", "Location", "Applied", "Posting"])
    ws.append(["Acme", "Data Analyst", "Chicago, IL", datetime(2026, 12, 3), "Apply"])
    ws["E3"].hyperlink = "https://www.indeed.com/viewjob?jk=abc123def4567890"
    out = io.BytesIO()
    book.save(out)
    got = read(out.getvalue())["jobs"]
    assert [tuple(j[k] for k in BASIC) for j in got] == [ACME] and got[0]["link"].endswith("abc123def4567890")


def test_jobhunters_own_downloads_come_back(tmp_path):
    job = {"match": 90, "title": "Data Analyst", "searched_title": "Data Analyst", "company": "Acme", "location": "Chicago, IL", "level": "Entry",
           "experience": "1 year", "level_reason": "Title", "pay": "", "date_posted": "2026-12-01", "date_collected": "2026-12-02", "source": "Indeed",
           "link": "https://www.indeed.com/viewjob?jk=abc123def4567890"}
    jobs = [job | {"application": {"id": "1"}}, job | {"title": "Cook", "application": None}, job | {"title": "Baker", "application": None, "maybe": {"id": "1"}}]
    for file in (to_csv(jobs), to_xlsx(jobs)):
        got = read(file)["jobs"]
        assert [(j["title"], j["sent"], j["applied_on"], j["notes"], j["source"]) for j in got] == [
            ("Data Analyst", True, "", "", "Indeed"), ("Cook", False, "", "", "Indeed"), ("Baker", False, "", "", "Indeed")]
        assert got[0]["link"] == job["link"]


@pytest.mark.parametrize("data", [b"", b"  \n ", b"%PDF-1.7 x", b"\x89PNG\r\n\x1a\n\x00\x00", b"\xd0\xcf\x11\xe0old", b"PK\x03\x04broken"])
def test_files_that_cannot_be_read_say_so(data):
    with pytest.raises(BadFile):
        read_jobs(data)


def test_odd_files_never_crash():
    for text in ("hello", "a,b\n\"unclosed,c\nd,e", ",,,\n,,,", "x\n" * 50, "Company\n", "Company,Role\n", "=1+1,@cmd\n+2,-3", "\ufeff\ufeff,\n1"):
        try:
            read(text)
        except BadFile:
            pass
