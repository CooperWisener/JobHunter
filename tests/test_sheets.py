"""Runs against a small in-memory Google Sheet that applies the same requests."""
from copy import deepcopy
from datetime import date, timedelta

import pytest

from conftest import make_job
from jobhunter.models import Job
from jobhunter.salary import salary_text
from jobhunter.sheets import ARCHIVE, COL, HEADERS, WIDTH, JobSheet, _link, _text

TODAY = date(2026, 12, 26)


class FakeSheet:
    """tabs: id -> {title, cols, grid}; each cell is a CellData dict."""

    def __init__(self):
        self.tabs = {0: dict(title="Sheet1", cols=26, grid=[[{} for _ in range(26)] for _ in range(5)])}
        self.fail_on = None

    def fetch_sheet_metadata(self):
        return {"sheets": [{"properties": {"sheetId": i, "title": t["title"], "gridProperties": {
            "rowCount": len(t["grid"]), "columnCount": t["cols"]}}} for i, t in self.tabs.items()]}

    @staticmethod
    def _val(cell):
        return next(iter(cell.get("userEnteredValue", {}).values()), "")

    def tab(self, title):
        return next(t for t in self.tabs.values() if t["title"] == title)

    def values_get(self, rng, params=None):
        rows = [[self._val(c) for c in r] for r in self.tab(rng.strip("'").replace("''", "'"))["grid"]]
        for r in rows:
            while r and r[-1] == "":
                r.pop()
        while rows and not rows[-1]:
            rows.pop()
        return {"values": rows} if rows else {}

    def batch_update(self, body):
        backup = deepcopy(self.tabs)
        try:
            for req in body["requests"]:
                [(kind, r)] = req.items()
                getattr(self, "_" + kind)(r)
        except Exception:
            self.tabs = backup      # all or nothing, like the real one
            raise

    def _addSheet(self, r):
        p = r["properties"]
        assert p["sheetId"] not in self.tabs
        g = p["gridProperties"]
        self.tabs[p["sheetId"]] = dict(title=p["title"], cols=g["columnCount"],
                                       grid=[[{} for _ in range(g["columnCount"])] for _ in range(g["rowCount"])])

    def _updateSheetProperties(self, r): pass
    def _updateDimensionProperties(self, r): pass

    def _updateCells(self, r):
        s = r["start"]
        for i, row in enumerate(r["rows"]):
            for j, c in enumerate(row["values"]):
                self.tabs[s["sheetId"]]["grid"][s["rowIndex"] + i][s["columnIndex"] + j] = deepcopy(c)

    def _appendCells(self, r):
        t = self.tabs[r["sheetId"]]
        if t["title"] == self.fail_on:
            raise OSError("network down")
        last = max((i for i, row in enumerate(t["grid"]) if any(self._val(c) != "" for c in row)), default=-1)
        for n, row in enumerate(r["rows"], start=last + 1):
            if n >= len(t["grid"]):
                t["grid"].append([{} for _ in range(t["cols"])])
            t["grid"][n][:len(row["values"])] = deepcopy(row["values"])

    def _appendDimension(self, r):
        t = self.tabs[r["sheetId"]]
        if r["dimension"] == "ROWS":
            t["grid"] += [[{} for _ in range(t["cols"])] for _ in range(r["length"])]
        else:
            t["cols"] += r["length"]
            for row in t["grid"]:
                row += [{} for _ in range(r["length"])]

    def _copyPaste(self, r):
        s, d = r["source"], r["destination"]
        assert d["endRowIndex"] <= len(self.tabs[d["sheetId"]]["grid"])
        assert d["endColumnIndex"] <= self.tabs[d["sheetId"]]["cols"]
        cells = self.tabs[s["sheetId"]]["grid"][s["startRowIndex"]][s["startColumnIndex"]:s["endColumnIndex"]]
        self.tabs[d["sheetId"]]["grid"][d["startRowIndex"]][d["startColumnIndex"]:d["endColumnIndex"]] = deepcopy(cells)

    def _deleteDimension(self, r):
        g = r["range"]
        grid = self.tabs[g["sheetId"]]["grid"]
        assert len(grid) - 1 > g["endIndex"] - g["startIndex"], "can't delete all unfrozen rows"
        del grid[g["startIndex"]:g["endIndex"]]

    def _sortRange(self, r):
        assert "endColumnIndex" not in r["range"] and "endRowIndex" not in r["range"]
        t = self.tabs[r["range"]["sheetId"]]
        body = t["grid"][1:]
        for spec in reversed(r["sortSpecs"]):
            i = spec["dimensionIndex"]
            filled = sorted((x for x in body if self._val(x[i]) != ""), key=lambda x: self._val(x[i]), reverse=True)
            body = filled + [x for x in body if self._val(x[i]) == ""]
        t["grid"][1:] = body

    # helpers for tests
    def rows(self, title):
        return self.values_get(title).get("values", [])[1:]

    def set(self, title, job_id, column, value):
        for row in self.tab(title)["grid"]:
            if self._val(row[COL["Job ID"]]) == job_id:
                row[column]["userEnteredValue"] = {"stringValue": value}
                return
        raise KeyError(job_id)


def job(n, posted=0, collected=0, category="Data Analyst", **kw) -> Job:
    return make_job(f"Data Analyst {n}", category=category, job_id=f"id{n}", level="Entry",
                    date_posted=TODAY - timedelta(days=posted), date_collected=TODAY - timedelta(days=collected), **kw)


def applied(fake, title="Data Analyst"):
    return {r[COL["Job ID"]]: r[COL["Applied"]] for r in fake.rows(title)}


@pytest.fixture
def fake():
    return FakeSheet()


def sync(fake, jobs, days=30, tabs=("Data Analyst",), today=TODAY):
    return JobSheet(fake).sync(jobs, list(tabs), days, today)


def test_first_run_creates_tabs_and_rows(fake):
    res = sync(fake, [job(1, posted=5), job(2, posted=1)], tabs=("Data Analyst", "Salesforce Admin"))
    assert res.added == {"Data Analyst": 2, "Salesforce Admin": 0} and not res.errors
    assert fake.values_get("Data Analyst")["values"][0] == HEADERS
    assert [r[COL["Job ID"]] for r in fake.rows("Data Analyst")] == ["id2", "id1"]     # newest first
    assert applied(fake) == {"id1": "N", "id2": "N"}
    cell = fake.tab("Data Analyst")["grid"][1][COL["Applied"]]
    assert cell["dataValidation"]["condition"]["type"] == "ONE_OF_LIST"


def test_rerun_adds_only_new_and_keeps_applied(fake):
    sync(fake, [job(n, posted=n) for n in range(1, 6)])
    fake.set("Data Analyst", "id2", COL["Applied"], "Y")
    fake.set("Data Analyst", "id4", COL["Applied"], "Y")
    fake.set("Data Analyst", "id4", WIDTH, "my note")          # a column you added
    # New jobs land above, between and below the existing ones.
    res = sync(fake, [job(2, posted=2), job(6, posted=0), job(7, posted=3), job(8, posted=9)])
    assert res.added["Data Analyst"] == 3 and not res.errors
    assert {j.job_id for j in res.saved} == {"id2", "id6", "id7", "id8"}
    assert applied(fake) == {"id1": "N", "id2": "Y", "id3": "N", "id4": "Y", "id5": "N",
                             "id6": "N", "id7": "N", "id8": "N"}
    [row] = [r for r in fake.rows("Data Analyst") if r[COL["Job ID"]] == "id4"]
    assert row[WIDTH] == "my note" and row[0] == "Data Analyst 4"


def test_archive_moves_old_unapplied_rows_only(fake):
    sync(fake, [job(1, collected=40), job(2, collected=40), job(3, collected=30), job(4, collected=31)], days=None)
    fake.set("Data Analyst", "id1", COL["Applied"], "Y")
    fake.set("Data Analyst", "id2", WIDTH, "my note")
    res = sync(fake, [job(5)])
    assert res.archived["Data Analyst"] == 2 and not res.errors
    assert applied(fake) == {"id1": "Y", "id3": "N", "id5": "N"}
    arch = {r[COL["Job ID"]]: r for r in fake.rows(ARCHIVE)}
    assert set(arch) == {"id2", "id4"}
    assert arch["id2"][WIDTH] == "Data Analyst" and arch["id2"][WIDTH + 2] == "my note"
    # Archived jobs don't come back, and a later archive doesn't overwrite these.
    sync(fake, [job(2), job(6, collected=50)])
    assert sync(fake, []).archived["Data Analyst"] == 1
    assert {r[COL["Job ID"]] for r in fake.rows(ARCHIVE)} == {"id2", "id4", "id6"}


def test_archiving_every_row(fake):
    sync(fake, [job(n, collected=60) for n in range(3)], days=None)
    fake.tab("Data Analyst")["grid"] = fake.tab("Data Analyst")["grid"][:4]    # no blank rows left
    assert not sync(fake, []).errors
    assert fake.rows("Data Analyst") == [] and len(fake.rows(ARCHIVE)) == 3


def test_changed_header_leaves_tab_alone(fake):
    sync(fake, [job(1)])
    fake.tab("Data Analyst")["grid"][0][COL["Applied"]] = _text("Did I apply?")
    before = deepcopy(fake.tab("Data Analyst"))
    admin = job(3, category="Salesforce Admin")
    res = sync(fake, [job(2), admin], tabs=("Data Analyst", "Salesforce Admin"))
    assert fake.tab("Data Analyst") == before and len(res.errors) == 1
    assert res.saved == [admin]        # job 2 isn't recorded as seen, so a later run retries it


def test_failed_tab_changes_nothing_and_is_retried(fake):
    sync(fake, [job(1, collected=40)], days=None)
    fake.fail_on = "Data Analyst"
    res = sync(fake, [job(2)])
    assert res.saved == [] and res.errors
    assert applied(fake) == {"id1": "N"} and fake.rows(ARCHIVE) == []
    fake.fail_on = None
    assert sync(fake, [job(2)]).added["Data Analyst"] == 1


def test_text_is_never_a_formula():
    assert _text("=IMPORTXML(1)") == {"userEnteredValue": {"stringValue": "=IMPORTXML(1)"}}
    assert _link('https://x.com/a"),EVIL("')["userEnteredValue"]["formulaValue"].count('"') == 4
    assert _link("javascript:alert(1)") == {}


@pytest.mark.parametrize("args,expected", [
    ((70000, 85000, "yearly"), "$70,000–$85,000"),
    ((25.79, 25.79, "hourly"), "$53,643"),
    ((5193, 7968, "monthly"), "$62,316–$95,616"),
    ((60000, None, "yearly"), "$60,000"),
    ((None, None, None), ""),
    ((60000, 80000, "yearly", "USD", "estimated"), "$60,000–$80,000 (est.)"),
])
def test_salary_text(args, expected):
    assert salary_text(*args) == expected


def test_csv_round_trip():
    j = job(1, min_amount=30.0, interval="hourly", level_basis="Title: 'junior'")
    back = Job.from_row({k: "" if v is None else str(v) for k, v in j.to_row().items()})
    assert back == j
