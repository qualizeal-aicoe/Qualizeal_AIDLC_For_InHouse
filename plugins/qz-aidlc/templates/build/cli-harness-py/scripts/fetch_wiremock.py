"""Download the WireMock standalone jar the end-to-end tests run against, check it against the SHA-256 that Maven
Central publishes for it, and keep it in .cache/. Run once: `uv run python scripts/fetch_wiremock.py`.

A file that does not match is deleted, never used. A busy server (429 or a 5xx) or a dropped connection is tried again,
five tries in all, after the pause the server asks for or one that grows, never more than a minute. To move to another
WireMock version, change both lines below, taking the new SHA-256 from the .sha256 file next to the jar on
repo1.maven.org."""
from __future__ import annotations

import hashlib
import os
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

VERSION = "3.13.2"
SHA256 = "d097b19bd483c5038479b13a5c71e9faf8f2f5106584f0c120a7770ab0bdb367"
URL = f"https://repo1.maven.org/maven2/org/wiremock/wiremock-standalone/{VERSION}/wiremock-standalone-{VERSION}.jar"
DEST = Path(__file__).resolve().parents[1] / ".cache" / f"wiremock-standalone-{VERSION}.jar"
TRIES = 5
BUSY = {429, 500, 502, 503, 504}         # a server that may answer if asked again


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def download(part: Path) -> None:
    for attempt in range(1, TRIES + 1):
        try:
            with urllib.request.urlopen(URL, timeout=120) as r, part.open("wb") as out:
                for block in iter(lambda: r.read(1 << 20), b""):
                    out.write(block)
            return
        except urllib.error.HTTPError as e:              # before URLError: an HTTPError is one
            if e.code not in BUSY or attempt == TRIES:
                raise
            asked = (e.headers.get("Retry-After") or "").strip()
            pause = min(60.0, float(asked)) if asked.isdigit() else min(60.0, 5.0 * 2 ** (attempt - 1))
            why = f"the server answered {e.code}"
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if attempt == TRIES:
                raise
            pause, why = min(60.0, 5.0 * 2 ** (attempt - 1)), f"the connection failed ({e})"
        print(f"Try {attempt} of {TRIES}: {why}; trying again in {pause:.0f}s.", file=sys.stderr)
        time.sleep(pause)


def main() -> int:
    if DEST.is_file() and sha256(DEST) == SHA256:
        print(f"{DEST.name} is already here and matches its SHA-256.")
        return 0
    DEST.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=DEST.parent, suffix=".part")
    os.close(fd)
    part = Path(name)
    try:
        download(part)
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    got = sha256(part)
    if got != SHA256:
        part.unlink()
        print(f"The download's SHA-256 is {got}, not {SHA256}: deleted, not used.", file=sys.stderr)
        return 1
    part.replace(DEST)
    print(f"Downloaded {DEST.name} ({DEST.stat().st_size // 1024} KiB), SHA-256 checked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
