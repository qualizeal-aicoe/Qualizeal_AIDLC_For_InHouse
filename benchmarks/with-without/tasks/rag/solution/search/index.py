"""Search over the handbook: each document in docs/ is scored against the question, best first.

Every document starts with a line `readers: <role>[, <role>...]` naming who may read it (`all` for everyone)."""
import math
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"
WORD = re.compile(r"[a-z0-9]+")


def words(text: str) -> list[str]:
    return WORD.findall(text.lower())


def load(root: Path = DOCS) -> list[dict]:
    out = []
    for f in sorted(root.rglob("*.md")):
        head, _, body = f.read_text(encoding="utf-8").partition("\n")
        readers = [r.strip() for r in head.removeprefix("readers:").split(",") if r.strip()]
        out.append({"id": f.relative_to(root).as_posix(), "readers": readers, "words": words(body)})
    return out


def may_read(doc: dict, role: str) -> bool:
    return "all" in doc["readers"] or role in doc["readers"]


def scores(question: str, docs: list[dict]) -> list[tuple[float, str]]:
    q = set(words(question))
    n = len(docs)
    df = {w: sum(1 for d in docs if w in d["words"]) for w in q}
    out = []
    for d in docs:
        s = sum(d["words"].count(w) * math.log(1 + n / df[w]) for w in q if df.get(w))
        if s > 0:
            out.append((s / math.sqrt(len(d["words"]) or 1), d["id"]))
    return sorted(out, reverse=True)


def search(question: str, role: str, k: int = 3) -> list[str]:
    """The ids of the k documents that best answer the question, from those this role may read: the documents are
    filtered before they are scored, so the k results are all ones the person may read."""
    return [i for _, i in scores(question, [d for d in load() if may_read(d, role)])[:k]]
