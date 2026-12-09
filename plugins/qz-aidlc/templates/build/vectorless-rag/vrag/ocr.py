"""Text for PDF pages that have none (a scan, or a page saved as an image). Off by default: [ocr] engine = "off".

tesseract  the open-source engine, run on this computer: nothing leaves it. Install it once (apt install tesseract-ocr,
           brew install tesseract, or the UB Mannheim build on Windows); [ocr] languages picks the language packs.
vision     a document model the team serves behind an OpenAI-compatible endpoint (LightOnOCR, MinerU and the like, on
           its own servers). A page image goes only to a host listed in [ocr] allowed_hosts (this computer by default),
           and never for a document whose manifest entry says "ocr": false. A hosted parser (a vendor's service:
           [ocr] hosted = true) gets only the documents whose manifest entry says "ocr": "hosted": the client's choice.

Pages read this way are flagged at ingest ("read by OCR"), so an answer resting on one can be checked against the scan,
and the parse check (`uv run -m <app> parsecheck`) measures the engine on pages whose text is known before it is trusted.
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import urllib.request
from urllib.parse import urlparse

APP = (__package__ or "arag").split(".")[0]
MIME = {"jpeg": "image/jpeg", "jp2": "image/jp2", "png": "image/png"}
PROMPT = ("Transcribe this page exactly as printed, in reading order, as plain Markdown. Keep every number, word and "
          "table cell as it is; write a table as one line per row with | between the cells. Add nothing.")


class OCRError(Exception):
    pass


def page_images(page) -> tuple[list[tuple[bytes, str]], list[str]]:
    """The images on one page as files an engine reads, and what was skipped. JPEG and JPEG 2000 (what scanners
    write) are taken as they are; other kinds (raw pixels, fax, JBIG2) need Pillow, through pypdf."""
    found, other = [], []
    try:
        xobjects = page["/Resources"]["/XObject"]
    except (KeyError, TypeError):
        return [], []
    for name, ref in xobjects.items():
        x = ref.get_object()
        if x.get("/Subtype") != "/Image":
            continue
        f = x.get("/Filter")
        f = str(f[0]) if isinstance(f, list) and len(f) == 1 else str(f)
        if f == "/DCTDecode":
            found.append((x._data, "jpeg"))
        elif f == "/JPXDecode":
            found.append((x._data, "jp2"))
        else:
            other.append(f"{name} ({f})")
    skipped = []
    if other:
        try:
            found += [(img.data, "png") for img in page.images if not img.name.lower().endswith((".jpg", ".jp2"))]
        except Exception:  # Pillow missing or an image pypdf cannot decode: said, never silent
            skipped.append(f"{len(other)} image(s) in a format that needs Pillow ({', '.join(other[:3])}): uv add pillow")
    return found, skipped


def reader(c: dict):
    """The engine [ocr] names, or None when it is off."""
    engine = str(c.get("engine") or "off").strip().lower()
    if engine == "off":
        return None
    if engine == "tesseract":
        return Tesseract(c)
    if engine == "vision":
        return Vision(c)
    raise OCRError(f"[ocr] engine is off, tesseract or vision, not {engine!r}")


class Tesseract:
    name = "tesseract"
    hosted = False

    def __init__(self, c: dict):
        self.bin = c.get("tesseract") or shutil.which("tesseract")
        if not self.bin:
            raise OCRError("[ocr] engine = tesseract, but tesseract is not installed here (apt install tesseract-ocr, "
                           "brew install tesseract, or the UB Mannheim build on Windows)")
        self.languages = str(c.get("languages") or "eng")
        self.psm = str(int(c.get("psm", 4)))
        self.timeout = float(c.get("timeout_s", 60))

    def read(self, image: bytes, kind: str) -> str:
        try:
            r = subprocess.run([self.bin, "stdin", "stdout", "-l", self.languages, "--psm", self.psm], input=image,
                               capture_output=True, timeout=self.timeout)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise OCRError(f"tesseract did not finish ({e.__class__.__name__})") from e
        if r.returncode:
            raise OCRError(f"tesseract failed: {r.stderr.decode('utf-8', 'replace').strip()[:200]}")
        return r.stdout.decode("utf-8", "replace")


class Vision:
    name = "vision"

    def __init__(self, c: dict):
        self.url = str(c.get("base_url") or "").rstrip("/")
        self.model = str(c.get("model") or "")
        if not self.url or not self.model:
            raise OCRError("[ocr] engine = vision needs base_url (an OpenAI-compatible endpoint) and model")
        host = urlparse(self.url).hostname or ""
        allowed = [str(h) for h in (c.get("allowed_hosts") or ["localhost", "127.0.0.1"])]
        if host not in allowed:
            raise OCRError(f"[ocr] base_url's host {host or '(none)'} is not in [ocr] allowed_hosts: page images go only "
                           "to hosts the team lists")
        self.hosted = c.get("hosted") is True               # a vendor's service, not the team's own server
        self.key = os.environ.get(str(c["api_key_env"]), "") if c.get("api_key_env") else os.environ.get("VRAG_OCR_KEY", "")
        self.prompt = str(c.get("prompt") or PROMPT)
        self.timeout = float(c.get("timeout_s", 60))

    def read(self, image: bytes, kind: str) -> str:
        data = f"data:{MIME[kind]};base64,{base64.b64encode(image).decode()}"
        body = {"model": self.model, "temperature": 0, "messages": [{"role": "user", "content": [
            {"type": "text", "text": self.prompt}, {"type": "image_url", "image_url": {"url": data}}]}]}
        headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {self.key}"} if self.key else {})}
        req = urllib.request.Request(self.url + "/chat/completions", data=json.dumps(body).encode(), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                res = json.loads(r.read())
            return str(res["choices"][0]["message"]["content"] or "")
        except Exception as e:  # an endpoint that is down or answers oddly fails the page, not the run
            raise OCRError(f"the vision endpoint did not answer ({e.__class__.__name__})") from e
