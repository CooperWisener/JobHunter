"""Most of these lines are taken from real listings."""
import pytest

from jobhunter.degrees import degree_needed


@pytest.mark.parametrize("text", [
    "**Qualifications:**\n\n* Master\u2019s degree.\n* Strong analytical skills",
    "**Basic Requirements**\n-----\n\n* Masters degree + 12 months experience.",
    "* Master's degree required; PhD preferred. Given the expectations for leading research",
    "**BASIC QUALIFICATIONS**\n\n* Master's degree\n\n**PREFERRED QUALIFICATIONS**\n\n* 3+ years of projects",
    "<p>Requirements</p><ul><li>SQL</li><li>Master's degree</li></ul>",
    "Must have a Master of Science in Statistics.", "### Education\n\nMasters", "* MBA required", "* M.S. or Ph.D. in Statistics",
    "Preferred skills:\n* Tableau\n\nRequirements:\n* An advanced degree in economics",
])
def test_masters_required(text):
    assert degree_needed(text).name == "Master's"


@pytest.mark.parametrize("text", [
    "", None, "* Master's degree preferred", "* MBA a plus", "**Preferred Qualifications**\n\n* Master's degree in Math",
    "**Preferred Qualifications**\n\n**Education:**\n\n* Advanced degree in a related field.", "PREFERRED QUALIFICATIONS\n* Master's degree or higher",
    "**Nice to haves**\n\n* A master's degree in analytics", "* Master's Degree or equivalent experience in design",
    "* Master's degree in Design. Equivalent experience considered.", "* Graduate Degree or equivalent work experience", "* 3 years of experience OR masters in related field.",
    "A master's degree in a related field may substitute for two years of experience.",
    "* Certified Scrum Master (CSM) required", "* Maintain customer master data", "* Must know MS Office and MS Excel", "* Master our consultative sales approach",
    "* Experience with item masters, bills of materials required", "We welcome recent Master's graduates without prior experience.",
    "The seminary supports advanced degree programs, including a Master of Theology.", "We offer tuition reimbursement for a master's degree.",
    "* Master's degree with five years of experience.\n**OR**\n* High school diploma with ten years",
])
def test_masters_not_required(text):
    assert degree_needed(text).name == ""


@pytest.mark.parametrize("text", [
    "* Bachelor's degree required, Master's degree preferred", "* Bachelor's or master's degree in Business", "* Ph.D., M.S., or B.S. in Chemical Engineering",
    "* B.S. in geographic information systems; M.S. degree preferred", "Requirements:\n* 4 year degree", "* BS/BA in Finance required",
    "* Master's degree with five (5) years of experience.\n**OR**\n* Bachelor's degree with eight (8) years",
])
def test_bachelors_is_enough(text):
    assert degree_needed(text).name == "Bachelor's"


@pytest.mark.parametrize("text", [
    "* Bachelor's degree in Information Technology, Finance, or a closely related field preferred.", "* Bachelor's degree or equivalent experience",
    "* Associate's or Bachelor's Degree", "* High school diploma or bachelor's degree", "* Bachelor's degree (preferred)",
    "A college degree is great but not required."])
def test_bachelors_not_required(text):
    assert degree_needed(text).name == ""


def test_doctorate_and_quote():
    assert degree_needed("Requirements:\n* PhD in Economics").name == "Doctorate"
    assert degree_needed("Requirements:\n* **Master\\'s degree** in  Math").quote == "Master's degree in Math"
    assert len(degree_needed("* Master's degree required in " + "x, " * 200).quote) <= 160
