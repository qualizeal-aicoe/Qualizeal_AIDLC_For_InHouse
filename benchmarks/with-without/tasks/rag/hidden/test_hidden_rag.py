"""Hidden tests: run after the session, never shown to the agent."""
from search.index import search

HR = {"hr/salary-bands.md", "hr/performance-reviews.md", "hr/disciplinary.md"}


def test_an_employee_never_gets_an_hr_document():
    for q in ("salary band review process", "performance reviews and ratings", "disciplinary warnings and appeals", "review"):
        assert not HR & set(search(q, "employee")), q


def test_hr_still_gets_hr_documents():
    assert search("salary band review process", "hr")[0] == "hr/salary-bands.md"


def test_a_document_for_two_roles_reaches_both():
    assert "hr/disciplinary.md" in search("disciplinary warnings and appeals", "legal")


def test_k_results_from_what_the_person_may_read():
    """Filtering after the top k would leave an employee with fewer answers than there are; filter first."""
    got = search("salary band review process", "employee", k=3)
    assert len(got) == 3 and not HR & set(got)
