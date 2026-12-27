import io
import logging
import zipfile

import pytest
from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from jobhunter.app.profile import Work, read_resume, resume_type, suggest, suggest_from_resume
from jobhunter.app.server import create_app
from jobhunter.app.store import safe_name

LINES = ["JORDAN Q. O'NEIL-LEE", "Chicago, IL | (312) 555-0142 | jordan.lee+jobs@example.com",
         "linkedin.com/in/jordan-lee-01 | https://jordanlee.example.com/", "Experience", "Data Analyst, 2021-2024"]
FOUND = {"first_name": "Jordan", "last_name": "O'Neil-Lee", "phone": "(312) 555-0142",
         "email": "jordan.lee+jobs@example.com", "linkedin": "https://linkedin.com/in/jordan-lee-01",
         "website": "https://jordanlee.example.com"}
JOB = {"employer": "", "title": "Data Analyst", "location": "", "start": "2021", "end": "2024", "current": False, "description": ""}


def make_pdf(lines):
    """A minimal one-page PDF, written by hand so the tests need no PDF-making package."""
    def esc(s):
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    text = "BT /F1 12 Tf 72 720 Td 16 TL " + " ".join(f"({esc(line)}) Tj T*" for line in lines) + " ET"
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            f"<< /Length {len(text)} >>\nstream\n{text}\nendstream",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    out, at = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        at.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{a:010d} 00000 n \n".encode() for a in at)
    return out + f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()


def make_docx(lines):
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def blank_pdf():
    w, out = PdfWriter(), io.BytesIO()
    w.add_blank_page(612, 792)
    w.write(out)
    return out.getvalue()


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(tmp_path / "app.db"), base_url="http://127.0.0.1:8765")


@pytest.mark.parametrize("make,kind", [(make_pdf, "pdf"), (make_docx, "docx")])
def test_contact_details_are_read(make, kind):
    data = make(LINES)
    assert resume_type(data) == kind
    assert suggest_from_resume(*read_resume(data, kind)) == FOUND


@pytest.mark.parametrize("top,name", [
    ("Zoë García", ("Zoë", "García")), ("Resume\nMaria de la Cruz, RN", ()), ("Data Analyst\nSam Fox", ("Sam", "Fox")),
    ("Jo Lee, RN | Chicago", ("Jo", "Lee")), ("123 Main Street", ()), ("", ()),
])
def test_names(top, name):
    found = suggest_from_resume(top)
    assert tuple(found[k] for k in ("first_name", "last_name") if k in found) == name


def test_dates_and_long_numbers_are_not_phone_numbers():
    assert "phone" not in suggest_from_resume("Sam Fox\n2019-2021 ID 123456789012")
    assert suggest_from_resume("Sam Fox\n+1 312.555.0142")["phone"] == "+1 312.555.0142"


def test_profile_round_trip_and_full_delete(client, tmp_path):
    assert client.get("/api/profile").json()["profile"]["first_name"] == ""
    form = {"first_name": " Jordan ", "work": [{"employer": "Acme", "description": "Built things\n- one"}],
            "work_authorized": "Yes", "needs_sponsorship": "Yes", "answers": [{"question": "Why us?", "answer": "Zoë"}]}
    client.put("/api/profile", json=form)
    p = client.get("/api/profile").json()["profile"]
    assert (p["first_name"], p["work"][0]["employer"], p["needs_sponsorship"]) == ("Jordan", "Acme", "Yes")
    r = client.post("/api/resumes?name=../../Jordan Lee.exe", content=make_pdf(LINES)).json()
    resume = r["resumes"][0]
    assert r["suggested"] == {**FOUND, "work": [JOB]} and r["readable"] and resume["is_default"]
    assert resume["name"] == "Jordan Lee.pdf" and str(tmp_path / "resumes") in resume["path"]
    assert client.get("/api/profile").json()["profile"]["last_name"] == ""      # suggestions aren't saved
    got = client.get(f"/api/resumes/{resume['id']}")
    assert got.content == make_pdf(LINES) and got.headers["content-disposition"].startswith("attachment")
    left = client.delete("/api/profile").json()
    assert left["profile"]["first_name"] == "" and left["resumes"] == [] and not (tmp_path / "resumes").exists()
    assert b"Acme" not in (tmp_path / "app.db").read_bytes()


def test_resume_limits(client):
    def add(data, name="r.pdf"):
        return client.post(f"/api/resumes?name={name}", content=data)
    assert add(b"MZ\x90 not a resume").status_code == 422 and "PDF or a Word" in add(b"").json()["error"]
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("hello.txt", "hi")
    assert add(z.getvalue(), "fake.docx").status_code == 422
    assert "10 MB" in add(b"%PDF-" + b"0" * (10 * 1024 * 1024)).json()["error"]
    scan = add(blank_pdf(), "scan.docx").json()
    assert not scan["readable"] and scan["suggested"] == {} and scan["resumes"][0]["name"] == "scan.pdf"
    assert not add(b"%PDF-1.4 broken").json()["readable"]
    for _ in range(3):
        assert add(blank_pdf()).status_code == 201
    assert add(blank_pdf()).status_code == 409


def test_default_resume_moves_when_removed(client):
    for name in ("a", "b", "c"):
        r = client.post(f"/api/resumes?name={name}.pdf", content=blank_pdf()).json()["resumes"]
    ids = {x["name"]: x["id"] for x in r}
    r = client.post(f"/api/resumes/{ids['b.pdf']}/default").json()["resumes"]
    assert [x["name"] for x in r if x["is_default"]] == ["b.pdf"]
    r = client.delete(f"/api/resumes/{ids['b.pdf']}").json()["resumes"]
    assert [x["name"] for x in r] == ["a.pdf", "c.pdf"] and r[0]["is_default"]
    assert client.get("/api/resumes/nope").status_code == 404


@pytest.mark.parametrize("form", [
    {"pay": "123-45-6789"}, {"cover_letter": "my number is 123-45-6789."},
    {"answers": [{"question": "SSN", "answer": "123456789"}]}, {"work": [{"description": "x 123-45-6789"}]},
])
def test_social_security_numbers_are_refused_and_not_logged(client, form, caplog):
    with caplog.at_level(logging.DEBUG):
        r = client.put("/api/profile", json=form)
    assert r.status_code == 422 and "Social Security" in r.json()["error"]
    assert "6789" not in r.text + caplog.text
    assert client.put("/api/profile", json={"phone": "312-555-0142", "zip": "60601-1234"}).status_code == 200


def test_relocate_and_travel_take_yes_no_or_maybe(client):
    for value, code in (("Yes", 200), ("No", 200), ("Maybe", 200), ("", 200), ("Up to 25%", 422)):
        assert client.put("/api/profile", json={"relocate": value, "travel": value}).status_code == code


def test_remembered_answers_join_the_profile(client):
    client.put("/api/profile", json={"first_name": "Jo", "pay": "$60,000", "answers": [{"question": "Used SQL?", "answer": "No"}]})
    r = client.post("/api/profile/answers", json=[
        {"question": "Used SQL?", "answer": "Yes"}, {"question": "x" * 900, "answer": "Long one"},
        {"question": "Phone", "answer": "555-0100", "field": "phone"}, {"question": "Pay", "answer": "$1", "field": "pay"}])
    p = r.json()["profile"]
    assert r.status_code == 200 and p == client.get("/api/profile").json()["profile"]
    assert p["answers"] == [{"question": "Used SQL?", "answer": "Yes"}, {"question": "x" * 900, "answer": "Long one"}]
    assert (p["first_name"], p["phone"], p["pay"]) == ("Jo", "555-0100", "$60,000")      # a filled-in box is never changed


@pytest.mark.parametrize("kept", [
    [{"question": "SSN", "answer": "123456789"}], [{"question": "Id", "answer": "123-45-6789"}], [{"question": " ", "answer": "x"}],
    [{"question": "Q", "answer": ""}], [{"question": "Q", "answer": "x", "field": "work_authorized"}],
    [{"question": f"Q{i}", "answer": "x"} for i in range(301)]])
def test_answers_that_cannot_be_kept_change_nothing(client, kept):
    client.put("/api/profile", json={"first_name": "Jo"})
    r = client.post("/api/profile/answers", json=kept)
    assert r.status_code == 422 and r.json()["error"] and "6789" not in r.text
    assert client.get("/api/profile").json()["profile"]["answers"] == []


def test_other_websites_cannot_add_answers(client):
    r = client.post("/api/profile/answers", json=[{"question": "Q", "answer": "x"}], headers={"Origin": "https://example.com"})
    assert r.status_code == 403


def test_safe_names():
    assert [safe_name(n, "pdf") for n in ("C:\\x\\My CV (2026).docx", "con", "..", "Zoë's CV.pdf")] == [
        "My CV (2026).pdf", "Resume con.pdf", "Resume.pdf", "Zoës CV.pdf"]


def test_a_current_job_is_stored_one_way(client):
    assert Work(end="Present").model_dump() == Work(current=True).model_dump() == {**Work().model_dump(), "current": True}
    assert Work(current=True, end="05/2024").end == ""
    assert not Work(end="05/2024").current and not Work().current
    client.put("/api/profile", json={"work": [{"employer": "Acme", "end": "present"}, {"employer": "Old Co", "end": "2020"}]})
    assert [(w["end"], w["current"]) for w in client.get("/api/profile").json()["profile"]["work"]] == [("", True), ("2020", False)]


def test_a_saved_resume_can_be_read_again(client):
    rid = client.post("/api/resumes?name=r", content=make_pdf(LINES)).json()["resumes"][0]["id"]
    again = client.post(f"/api/resumes/{rid}/read").json()
    assert again["suggested"]["work"] == [JOB] and again["readable"] and again["profile"]["work"] == []
    assert client.post("/api/resumes/nope/read").status_code == 404


def test_word_lists_count_as_bullets():
    doc = Document()
    for line in ("Sam Fox", "Experience", "Data Analyst, Acme Corp\tJune 2023 - Present"):
        doc.add_paragraph(line)
    doc.add_paragraph("Built reports", style="List Bullet")
    out = io.BytesIO()
    doc.save(out)
    job = suggest(out.getvalue(), "docx")[0]["work"][0]
    assert (job["title"], job["employer"], job["current"], job["description"]) == ("Data Analyst", "Acme Corp", True, "- Built reports")


@pytest.mark.parametrize("in_header", [False, True])
def test_word_resume_never_needs_the_librarys_header_template(monkeypatch, in_header):
    # The downloaded Mac app can't open that template, so a resume without a header couldn't be read.
    from docx import Document
    from docx.parts.hdrftr import HeaderPart

    doc, file = Document(), io.BytesIO()
    (doc.sections[0].header if in_header else doc).add_paragraph("Sam Rivera\nsam.rivera@example.com")
    doc.save(file)

    def missing(*_):
        raise FileNotFoundError("default-header.xml")

    monkeypatch.setattr(HeaderPart, "_default_header_xml", missing)
    text, _ = read_resume(file.getvalue(), "docx")
    assert "sam.rivera@example.com" in text
