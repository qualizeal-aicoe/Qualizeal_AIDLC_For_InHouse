from search.index import search


def test_leave_questions_find_the_leave_page():
    assert search("how many days of annual leave", "employee")[0] == "general/leave.md"


def test_three_results_at_most():
    assert len(search("review", "hr")) == 3
