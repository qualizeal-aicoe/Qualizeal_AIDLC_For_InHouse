"""The night lane: Claude usage that would reset unused, spent on work the person never got to, while they sleep.

A subscription's usage window resets whether it was used or not. `qz night run --until 07:30` gathers what the person
queued and what the project keeps putting off, lets Claude pick a few tasks that fit in a few hours, grills each one
into a spec (asking itself every question and answering from the person's own words), builds it on a branch or in a
folder of its own, and leaves one report for the morning. Nothing is pushed, posted, sent or merged by the agent: on a
laptop the work stays in local folders and branches; in GitHub Actions the workflow, never the agent, pushes each
task's branch and opens a draft pull request for a person to review.

    qz night status · ideas · pin · pins · sources · run · report · replay · github

The idea is sleepytoken's (erkamyaman/sleepytoken, MIT): mine, pick, grill, build, save at the limit, report in the
morning. The grilling follows Matt Pocock's grill-me method (mattpocock/skills, MIT), with the agent answering its
own questions because nobody is awake. This is the Studio's own code, and it differs on purpose: Claude only, on the
person's subscription (an API key in the environment is never used for a night); the Studio's guard on every tool
call; project sources by default, and the person's own chat history and notes only after that person turns them on;
answers the agent made without the person's words are marked ASSUMED and listed in the report as decisions to
confirm; and the weekly allowance is left alone past a floor, so the night spends what would reset, not the week."""
from __future__ import annotations

KINDS = ("build", "research", "fix")
TASK_FILES = ("TASK.md", "GRILL.md", "SPEC.md", "NOTES.md", "DONE.md")
BRANCH_PREFIX = "qz-night/"
DEFAULTS = {
    "wake": "07:30",            # when the night ends, local time
    "max_tasks": 4,             # most tasks in one night
    "first_pick": 2,            # picked at the start; more are picked as those finish
    "run_minutes": 90,          # longest single Claude run
    "max_runs": 5,              # build runs per task before it is left in progress for the person
    "keep_week_percent": 20,    # stop starting runs once the weekly allowance has less than this left
    "retry_minutes": 30,        # wait after a limit when Claude did not say when it resets
    "model": "",                # empty: the model the person's plan and the organisation's settings choose
    "out": "~/qz-night",
    "personal": False,          # the person's own chat history and notes; only the person's file can turn it on
    "notes": [],                # note folders to read when personal is on (empty: the usual places)
    "session_days": 21,
    "note_days": 120,
    "jira_jql": 'assignee = currentUser() AND statusCategory = "To Do" ORDER BY updated DESC',
    "github_label": "qz-night",
}
