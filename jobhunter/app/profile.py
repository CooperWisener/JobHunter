"""The details a person reuses on applications, and reading contact details from a resume.

Nothing here is ever logged or sent anywhere: it is stored on this computer and shown back to its owner.
There are deliberately no fields for Social Security number, birth date, bank details, passwords,
or race, gender, disability and veteran status.
"""
from __future__ import annotations

import io
import re
import zipfile
from typing import Annotated, Literal

from docx import Document
from pydantic import BaseModel, StringConstraints, model_validator
from pypdf import PdfReader

from jobhunter.app.work_history import best_jobs

MAX_RESUME_BYTES = 10 * 1024 * 1024
_MAX_UNZIPPED = 100 * 1024 * 1024
_SSN = re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")
_SSN_QUESTION = re.compile(r"social security|\bssn\b", re.I)


def has_ssn(text: str) -> bool:
    return bool(_SSN.search(text))

Line = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Text = Annotated[str, StringConstraints(max_length=10_000)]
Question = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]     # some forms ask at length
YesNo = Literal["", "Yes", "No"]
YesNoMaybe = Literal["", "Yes", "No", "Maybe"]


class Work(BaseModel):
    employer: Line = ""
    title: Line = ""
    location: Line = ""
    start: Line = ""
    end: Line = ""
    current: bool = False
    description: Text = ""

    @model_validator(mode="after")
    def _still_there(self):
        if re.fullmatch(r"(?i)(to |until )?(present|current(ly)?|now|today|ongoing)", self.end):
            self.current = True
        if self.current:
            self.end = ""       # kept in one place only, so the two can't disagree
        return self


class School(BaseModel):
    school: Line = ""
    degree: Line = ""
    subject: Line = ""
    start: Line = ""
    end: Line = ""


class Answer(BaseModel):
    question: Question = ""
    answer: Text = ""


class Remembered(BaseModel):
    """An answer typed on an application form that the person chose to keep."""
    question: Annotated[Question, StringConstraints(min_length=1)]
    answer: Annotated[Text, StringConstraints(min_length=1)]
    # The profile box it belongs in, if there is one and it was empty.
    field: Literal["", "first_name", "last_name", "preferred_name", "email", "phone", "street", "city", "state", "zip", "country",
                   "linkedin", "github", "website", "skills", "start_date", "pay", "heard_about"] = ""


class Profile(BaseModel):
    first_name: Line = ""
    last_name: Line = ""
    preferred_name: Line = ""
    email: Line = ""
    phone: Line = ""
    street: Line = ""
    city: Line = ""
    state: Line = ""
    zip: Line = ""
    country: Line = ""
    linkedin: Line = ""
    github: Line = ""
    website: Line = ""
    skills: Text = ""
    work: list[Work] = []
    education: list[School] = []
    # Two separate questions: someone can truthfully answer yes to both.
    work_authorized: YesNo = ""
    needs_sponsorship: YesNo = ""
    start_date: Line = ""
    pay: Line = ""
    heard_about: Line = ""
    relocate: YesNoMaybe = ""
    travel: YesNoMaybe = ""
    answers: list[Answer] = []
    cover_letter: Text = ""

    @model_validator(mode="after")
    def _check(self):
        if max(len(self.work), len(self.education)) > 50:
            raise ValueError("Keep each list to 50 entries or fewer.")
        if len(self.answers) > 300:
            raise ValueError("You can keep 300 answers of your own. Remove some you no longer need.")
        if any(_SSN.search(text) for text in _texts(self.model_dump())) or any(
                _SSN_QUESTION.search(a.question) and re.search(r"\d", a.answer) for a in self.answers):
            raise ValueError("That looks like a Social Security number. Don't keep it here; "
                             "type it only on an employer's own form.")
        return self


def remember(profile: Profile, kept: list[Remembered]) -> Profile:
    """The profile with these answers added. A question that's already there gets the new answer."""
    data = profile.model_dump()
    for r in kept:
        if r.field:
            data[r.field] = data[r.field] or r.answer
            continue
        same = next((a for a in data["answers"] if a["question"] == r.question), None)
        if same:
            same["answer"] = r.answer
        else:
            data["answers"].append({"question": r.question, "answer": r.answer})
    return Profile(**data)


class Notes(BaseModel):
    """Notes about an application the person has sent."""
    notes: Text = ""

    @model_validator(mode="after")
    def _check(self):
        if _SSN.search(self.notes):
            raise ValueError("That looks like a Social Security number. Don't keep it here.")
        return self


def _texts(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _texts(v)
    elif isinstance(value, list):
        for v in value:
            yield from _texts(v)


class BadResume(ValueError):
    """The file can't be used. The message is written for the person uploading it."""


def resume_type(data: bytes) -> str:
    """'pdf' or 'docx', judged by what's inside the file and not by its name."""
    if len(data) > MAX_RESUME_BYTES:
        raise BadResume("That file is over 10 MB. Save a smaller version and try again.")
    if data[:1024].lstrip().startswith(b"%PDF-"):
        return "pdf"
    if data[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if "word/document.xml" in z.namelist() and sum(i.file_size for i in z.infolist()) < _MAX_UNZIPPED:
                    return "docx"
        except zipfile.BadZipFile:
            pass
    raise BadResume("Upload a PDF or a Word file that ends in .docx.")


def read_resume(data: bytes, kind: str) -> tuple[str, list[str]]:
    """(text, link addresses). Empty if the file can't be read, such as a scan or a locked PDF."""
    try:
        return _read_pdf(data) if kind == "pdf" else _read_docx(data)
    except Exception:       # the libraries raise many kinds of error on odd files; the details could quote the resume
        return "", []


def _read_pdf(data: bytes) -> tuple[str, list[str]]:
    pages = PdfReader(io.BytesIO(data)).pages[:3]
    links = []
    for page in pages:
        for note in page.get("/Annots") or []:
            uri = (note.get_object().get("/A") or {}).get("/URI")
            if uri:
                links.append(str(uri))
    return "\n".join(p.extract_text() or "" for p in pages), links


def _read_docx(data: bytes) -> tuple[str, list[str]]:
    doc = Document(io.BytesIO(data))
    # Only headers the file really has. Asking for a missing one makes python-docx add it from a template
    # file, which it can't find in the downloaded Mac app.
    lines = [p.text for s in doc.sections if not s.header.is_linked_to_previous for p in s.header.paragraphs]
    for block in doc.iter_inner_content():
        if hasattr(block, "rows"):
            lines += [cell.text for row in block.rows for cell in row.cells]
        else:
            listed = "list" in (block.style.name or "").lower() or (block._p.pPr is not None and block._p.pPr.numPr is not None)
            lines.append(("\u2022 " if listed and block.text.strip() else "") + block.text)      # Word keeps the bullet itself out of the text
    links = [r.target_ref for r in doc.part.rels.values() if r.reltype.endswith("/hyperlink")]
    return "\n".join(lines), links


def suggest(data: bytes, kind: str) -> tuple[dict, bool]:
    """(details found in a resume for its owner to check, whether it had any text)."""
    text, links = read_resume(data, kind)
    texts = [text]
    if kind == "pdf" and text.strip():
        try:        # the same words, in the order they appear on the page
            texts.append("\n".join(p.extract_text(extraction_mode="layout") or "" for p in PdfReader(io.BytesIO(data)).pages[:3]))
        except Exception:
            pass
    found = suggest_from_resume(text, links)
    if jobs := best_jobs(texts):
        found["work"] = jobs
    return found, bool(text.strip())


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?<![\d-])(?:\+?1[\s.-]*)?\(?\d{3}\)?[\s.-]*\d{3}[\s.-]*\d{4}(?![\d-])")
_LINKEDIN = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w%-]+", re.I)
_GITHUB = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[\w-]+", re.I)
_URL = re.compile(r"https?://[^\s|,;<>()]+", re.I)
_NOT_A_NAME = re.compile(r"resume|curriculum|vitae|profile|summary|objective|experience|education|contact|skills|"
                         r"analyst|engineer|manager|developer|nurse|specialist|consultant|administrator|assistant|"
                         r"street|avenue|university|college", re.I)


def suggest_from_resume(text: str, links: list[str] = ()) -> dict[str, str]:
    """Contact details found in a resume, for its owner to check. Only what was found is included."""
    everything = text + "\n" + "\n".join(links)
    out = dict(zip(("first_name", "last_name"), _name(text)))
    if m := _EMAIL.search(everything):
        out["email"] = m.group(0)
    if m := _PHONE.search(text):
        out["phone"] = m.group(0).strip()
    for key, pattern in (("linkedin", _LINKEDIN), ("github", _GITHUB)):
        if m := pattern.search(everything):
            out[key] = "https://" + re.sub(r"^https?://", "", m.group(0), flags=re.I)
    for url in _URL.findall(everything):
        if not re.search(r"linkedin\.com|github\.com", url, re.I):
            out["website"] = url.rstrip("./")
            break
    return out


def _name(text: str) -> tuple[str, str] | tuple[()]:
    """The first line near the top that looks like a person's name."""
    lines = [line.strip() for line in text.splitlines() if line.strip()][:6]
    for line in lines:
        line = re.split(r"\s*[,|\u2022\u00b7]\s*|\s{3,}|\t", line)[0]           # "Jo Lee, RN | Chicago"
        words = [w for w in line.split() if not re.fullmatch(r"[A-Z]\.?", w)]     # drop a middle initial
        if 2 <= len(words) <= 4 and not _NOT_A_NAME.search(line) and all(
                re.fullmatch(r"[^\W\d_][^\W\d_'\u2019.-]*(?:['\u2019-][^\W\d_]+)*\.?", w) and w[0].isupper() for w in words):
            if line.isupper():
                words = [w.title() for w in words]
            return words[0], " ".join(words[1:])
    return ()
