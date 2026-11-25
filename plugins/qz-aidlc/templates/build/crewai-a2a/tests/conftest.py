"""Every test keeps its runs in scratch files of its own, never the project's .agent/state.db or .agent/crew.jsonl:
each test starts with no waiting runs and an empty sample payment system, and qz board crew shows only real runs."""
import os
import tempfile

import pytest

_SCRATCH = tempfile.mkdtemp(prefix="agent-tests-")
os.environ.setdefault("AGENT_STATE_DB", os.path.join(_SCRATCH, "state.db"))
os.environ.setdefault("AGENT_CREW_LOG", os.path.join(_SCRATCH, "crew.jsonl"))
os.environ.setdefault("AGENT_MODE", "stub")


@pytest.fixture(autouse=True)
def _state_db(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENT_STATE_DB", str(tmp_path / "state.db"))
    monkeypatch.setenv("AGENT_CREW_LOG", str(tmp_path / "crew.jsonl"))
