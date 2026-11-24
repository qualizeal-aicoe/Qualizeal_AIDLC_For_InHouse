"""Settings come from vrag.toml in the project folder; every value has a default here."""
from __future__ import annotations

import copy
import tomllib
from pathlib import Path

DEFAULTS: dict = {
    "corpus": {"path": "corpus", "manifest": "corpus/manifest.json"},
    "ocr": {"engine": "off", "languages": "eng", "psm": 4, "timeout_s": 60, "base_url": "", "model": "",
            "allowed_hosts": ["localhost", "127.0.0.1"], "hosted": False, "api_key_env": "", "max_cer": 0.02},
    "index": {"path": ".vrag/index.db"},
    "search": {"k": 5, "weights": [4.0, 2.0, 1.0], "synonyms": "", "include_superseded": False},
    "answer": {"strategy": "bm25", "min_coverage": 0.6, "max_sentences": 3},
    "guard": {"redact": ["phone", "card"], "mask_at_ingest": ["card", "id"], "blocked_terms": []},
    "llm": {"provider": "none", "navigate_model": "claude-haiku-5-5", "answer_model": "claude-sonnet-5-5",
            "max_tokens": 700, "timeout_s": 30},
    "users": {"employee": ["all"], "manager": ["all", "managers"], "hr": ["all", "hr", "managers"],
              "finance": ["all", "finance"]},
    "audit": {"path": ".vrag/audit.jsonl", "store_question": True},
    "identity": {"mode": "demo", "issuer": "", "audience": "", "jwks_url": "", "groups_claim": "groups",
                 "trusted_proxies": ["127.0.0.1/32", "::1/128"], "group_map": {}},
    "eval": {"golden": "evals/golden.jsonl", "thresholds": "evals/thresholds.json", "results": "evals/results"},
}


class Config:
    def __init__(self, root: Path, data: dict):
        self.root = root
        self.data = data

    def __getitem__(self, section: str) -> dict:
        return self.data[section]

    def path(self, section: str, key: str) -> Path:
        value = self.data[section][key]
        return (self.root / value) if value else Path()

    def groups(self, user: str) -> list[str]:
        users = self.data["users"]
        if user not in users:
            raise SystemExit(f"Unknown user '{user}'. Known users: {', '.join(users)} (set them in vrag.toml [users]).")
        return list(users[user])


def load(root: Path | None = None) -> Config:
    root = Path(root or Path.cwd()).resolve()
    data = copy.deepcopy(DEFAULTS)
    f = root / "vrag.toml"
    if f.exists():
        for section, values in tomllib.loads(f.read_text(encoding="utf-8")).items():
            if isinstance(values, dict):
                data.setdefault(section, {}).update(values)
    return Config(root, data)
