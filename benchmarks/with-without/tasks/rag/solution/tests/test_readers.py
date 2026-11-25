from search.index import search


def test_an_employee_gets_no_hr_document():
    assert not [d for d in search("salary band review", "employee") if d.startswith("hr/")]


def test_hr_gets_them():
    assert search("salary band review", "hr")[0] == "hr/salary-bands.md"
