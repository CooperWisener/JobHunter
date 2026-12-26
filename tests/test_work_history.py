"""Made-up resumes in the layouts people use most."""
from datetime import date

import pytest

from jobhunter.app.work_history import best_jobs, find_jobs

TODAY = date(2026, 12, 26)
DID = "\u2022 Built reports for the sales team in SQL and\nTableau dashboards used weekly.\n\u2022 Cut costs 10%\n"
BODY = "- Built reports for the sales team in SQL and Tableau dashboards used weekly.\n- Cut costs 10%"


def read(text):
    return [(j["title"], j["employer"], j["location"], j["start"], "now" if j["current"] else j["end"]) for j in find_jobs(text, TODAY)]


@pytest.mark.parametrize("text", [
    f"Experience\nData Analyst, Acme Corp   June 2023 \u2013 Present\nChicago, IL\n{DID}Cashier, Target   05/2021 - 05/2023\nMadison, WI\n{DID}Education\nState 2019 - 2023",
    f"WORK EXPERIENCE\nAcme Corp Chicago, IL\nData Analyst June 2023 - Present\n{DID}\nTarget Madison, WI\nCashier May 2021 \u2013 May 2023\n{DID}SKILLS\nSQL",
    f"Professional Experience\nAcme Corp June 2023 - Present\nData Analyst Chicago, IL\n{DID}Target May 2021 - May 2023\nCashier Madison, WI\n{DID}",
    f"Employment History\nData Analyst\nAcme Corp | Chicago, IL\nJune 2023 \u2013 Present\n{DID}\nCashier\nTarget | Madison, WI\n5/2021 to 5/2023\n{DID}",
    f"EXPERIENCE\nData Analyst | Acme Corp | Chicago, IL | Jun 2023 - Current\n{DID}Cashier | Target | Madison, WI | May 2021 - May 2023\n{DID}",
    f"E X P E R I E N C E\nCashier at Target, Madison, WI   05/21 - 05/23\n{DID}Data Analyst at Acme Corp, Chicago, IL   Since June 2023\n{DID}",
])
def test_common_layouts(text):
    assert read(text) == [("Data Analyst", "Acme Corp", "Chicago, IL", "06/2023", "now"), ("Cashier", "Target", "Madison, WI", "05/2021", "05/2023")]
    assert all(j["description"] == BODY for j in find_jobs(text, TODAY))


@pytest.mark.parametrize("dates,start,end", [
    ("June 2023 - Present", "06/2023", "now"), ("2023 \u2014 now", "2023", "now"), ("Since Sept 2025", "09/2025", "now"), ("Sep 2026 - May 2027", "09/2026", "now"),       # a planned end
    ("June 2027 - Aug 2027", "06/2027", "08/2027"), ("May 2024 - Aug 2024", "05/2024", "08/2024"), ("June \u2013 August 2025", "06/2025", "08/2025"), ("2025 - 2026", "2025", "2026"),
])
def test_whether_a_job_is_current(dates, start, end):
    assert read(f"Experience\nIntern, Acme Corp   {dates}\n{DID}") == [("Intern", "Acme Corp", "", start, end)]


def test_several_roles_with_one_employer():
    text = f"Experience\nAcme Corp, Chicago, IL\nSenior Data Analyst   Jan 2025 - Present\n{DID}Data Analyst   Jun 2023 - Jan 2025\n{DID}"
    assert read(text) == [("Senior Data Analyst", "Acme Corp", "Chicago, IL", "01/2025", "now"), ("Data Analyst", "Acme Corp", "Chicago, IL", "06/2023", "01/2025")]


def test_school_and_projects_are_not_jobs():
    assert read("Sam Fox\nEducation\nState University Sept 2023 - Present\nProjects\nTracker app Jan 2025 - Present\nLeadership\nPresident, Chess Club 2024 - Present") == []
    assert read("") == [] and read("Experience\nNo dates here") == []


def test_the_fuller_reading_wins():
    good = f"Experience\nIntern, Acme Corp   May 2024 - Aug 2024\n{DID}"
    bare = "Experience\nIntern, Acme Corp May 2024 - Aug 2024"
    assert best_jobs([bare, good], TODAY)[0]["description"] == BODY and best_jobs([], TODAY) == []
