import pytest

from jobhunter.matching import CLOSENESS, fix_spelling, matched_spans, title_match, words


@pytest.mark.parametrize("search,title", [
    ("Data Analyst", "Senior Data Analyst II (Remote)"),
    ("Data Analyst", "Analyst, Data"),
    ("Buisness Anaylst", "Business Analyst"),            # typos
    ("Salesforce Admin", "Salesforce Administrator"),
    ("SFDC Administrator", "Sr. Salesforce Admin"),
    ("BI Analyst", "Business Intelligence Analyst"),
    ("RN", "Registered Nurse - ICU"),
    ("Front End Developer", "Frontend Developer"),
    ("Staff Accountant", "Accountant I"),
])
def test_close(search, title):
    assert title_match(search, title) >= CLOSENESS["close"]


@pytest.mark.parametrize("search,title", [
    ("Data Analyst", "Reporting Analyst"),
    ("Software Engineer", "Software Developer"),
    ("Accountant", "Accounting Manager"),
    ("Electrician", "Electrical Technician"),
])
def test_related_is_at_least_broad_but_below_exact(search, title):
    assert CLOSENESS["broad"] <= title_match(search, title) < title_match(search, search) == 100


@pytest.mark.parametrize("search,title", [
    ("Data Analyst", "Tax Analyst"), ("Registered Nurse", "Registered Dietitian"),
    ("Electrician", "Data Analyst"), ("Project Manager", "Restaurant Manager"),
    ("Salesforce Admin", "Systems Administrator"), ("Nurse", "Purse Designer"),
    ("Data Analyst", ""), ("Data Analyst", "데이터 분석가"),
])
def test_unrelated(search, title):
    assert title_match(search, title) < CLOSENESS["broad"]


def test_topic_counts_more_than_role():
    assert title_match("Salesforce Consultant", "Salesforce Developer") > title_match("Salesforce Consultant", "Tax Consultant")


def test_level_words_are_ignored_unless_alone():
    assert words("Sr. SFDC Admin II") == ("salesforce", "administrator")
    assert title_match("Lead", "Lead") == 100


@pytest.mark.parametrize("typed,sent", [
    ("Sofware Enginer", "Software Engineer"), ("buisness anaylst", "business analyst"),
    ("Registerd Nurse", "Registered Nurse"), ("Acountant", "Accountant"), ("Electrican", "Electrician"),
])
def test_spelling_fixed(typed, sent):
    assert fix_spelling(typed) == sent


@pytest.mark.parametrize("title", [
    "Mechanical Engineer", "Mechanic", "Marketer", "Analytical Chemist", "Data Analysts", "C++ Developer",
    "Phlebotomist", "Actuary", "Audiologist", "Sonographer", "Salesforce CPQ Consultant", "Planer Operator",
    "Physical Therapist", "Practice Manager", "Accounts Payable Clerk", "Production Supervisor", "Estimator",
    "Electronics Technician", "Optometrist", "Epidemiologist", "Kubernetes Engineer", "Scrum Master",
    "Cardiologist", "Radiologist", "Biologist", "Zoologist", "Embalmer", "Sommelier", "Millwright", "Pipefitter",
])
def test_correct_titles_are_not_changed(title):
    assert fix_spelling(title) == title


def test_highlighted_words():
    title = "Sr. Salesforce Admin (Remote), Tax Team"
    assert [title[a:b] for a, b in matched_spans("SFDC Administrator", title)] == ["Salesforce", "Admin"]
    assert matched_spans("Data Analyst", "Truck Driver") == []
