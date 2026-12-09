"""Stage 1 · pages with no text layer: reported when OCR is off, read and flagged when an engine is set, never sent
to a host the team did not list, and measured by the parse check on pages whose text is known."""
import json
import shutil
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ingest = pytest.importorskip("arag.ingest", reason="stage 1 not built yet")
ocr = pytest.importorskip("arag.ocr", reason="stage 1 not built yet")
parsecheck = pytest.importorskip("arag.parsecheck", reason="stage 1 not built yet")

KIT = Path(__file__).resolve().parents[1]
# The sample pages are in evals/parse in the kit; in a solution the kit's own samples are test fixtures (tests/fixtures).
TRUTH = json.loads(next(p for p in (KIT / "evals" / "parse" / "truth.json", KIT / "tests" / "fixtures" / "evals" / "parse" / "truth.json")
                        if p.is_file()).read_text(encoding="utf-8"))


def page_text(p: dict) -> str:
    t = p.get("table")
    return "\n".join(p["lines"] + ([" | ".join(r) for r in [t["header"]] + t["rows"]] + t.get("after", []) if t else []))


class Stub:
    """An engine that 'reads' each sample page by returning its known text, in page order."""
    name = "stub"

    def __init__(self):
        self.n = 0

    def read(self, image: bytes, kind: str) -> str:
        assert kind == "jpeg" and image[:2] == b"\xff\xd8"          # the scanner's JPEG, taken as it is
        self.n += 1
        return page_text(TRUTH["pages"][self.n - 1])


class Endpoint:
    """An OpenAI-compatible chat endpoint on this computer that answers with the sample page's text."""
    def __init__(self):
        self.calls = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.calls.append(body)
                img = body["messages"][0]["content"][1]["image_url"]["url"]
                assert img.startswith("data:image/jpeg;base64,")
                text = page_text(TRUTH["pages"][(len(outer.calls) - 1) % len(TRUTH["pages"])])
                raw = json.dumps({"choices": [{"message": {"role": "assistant", "content": text}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *a):
                pass

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}/v1"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def test_a_scan_is_reported_when_ocr_is_off(project):
    secs = ingest.parse(project.root / "evals" / "parse" / "scanned-sample.pdf")
    assert len(secs) == 1 and secs[0].text == "" and secs[0].notes == [
        "pages 1, 2 of 2 have no text layer (a scan or an image): nothing on them can be found until they are run through OCR ([ocr] in arag.toml)"]
    nodes, flags = ingest.build("it/scan.pdf", {"title": "Scanned policy"}, secs)
    assert [f["kind"] for f in flags] == ["no-text-layer"]


def test_an_engine_reads_the_pages_and_each_is_flagged(project):
    secs = ingest.parse(project.root / "evals" / "parse" / "scanned-sample.pdf", Stub())
    text = "\n".join(s.text for s in secs)
    assert "Gift cards are not refundable." in text and "Rest of world | 19.90 | 49.00" in text
    assert secs[0].notes == ["pages 1, 2 of 2 read by OCR (stub): check names and numbers against the scan before relying on them"]
    nodes, flags = ingest.build("it/scan.pdf", {"title": "Scanned policy"}, secs)
    assert [f["kind"] for f in flags] == ["read-by-ocr"]


def test_the_parse_check_counts_the_errors_that_change_an_answer():
    p1, p2 = TRUTH["pages"]
    assert parsecheck.score_page(p1, page_text(p1)) == {"critical": [], "cer": 0.0}
    bad = page_text(p1).replace("2,500.00", "2,600.00").replace("are not refundable", "are refundable")
    kinds = [e["kind"] for e in parsecheck.score_page(p1, bad)["critical"]]
    assert kinds == ["number", "negation"]
    swapped = page_text(p2).replace("Zone | Standard | Express", "Zone | Express | Standard").replace("EU | 9.90 | 24.00", "EU | 24.00 | 9.90")
    got = parsecheck.score_page(p2, swapped)["critical"]
    assert [e["detail"].split(":")[0] for e in got] == ["headers out of order", "row cells moved or missing"]
    assert 0 < parsecheck.cer("Refunds are paid within 14 days.", "Refunds are paid within 41 days.") < 0.1


def test_a_vision_endpoint_gets_page_images_only_if_the_team_listed_it(project, monkeypatch):
    with pytest.raises(ocr.OCRError, match="allowed_hosts"):
        ocr.reader({"engine": "vision", "base_url": "https://ocr.example.com/v1", "model": "doc-model"})
    with pytest.raises(ocr.OCRError, match="off, tesseract or vision"):
        ocr.reader({"engine": "paddle"})
    ep = Endpoint()
    try:
        corpus = project.root / project["corpus"]["path"]
        shutil.copy(project.root / "evals" / "parse" / "scanned-sample.pdf", corpus / "scan.pdf")
        shutil.copy(project.root / "evals" / "parse" / "scanned-sample.pdf", corpus / "scan-private.pdf")
        man = corpus / "manifest.json"
        m = json.loads(man.read_text(encoding="utf-8"))
        m["documents"]["scan.pdf"] = {"title": "Scanned refund policy", "acl": ["all"]}
        m["documents"]["scan-private.pdf"] = {"title": "Scanned contract", "acl": ["all"], "ocr": False}
        man.write_text(json.dumps(m), encoding="utf-8")
        project.data["ocr"].update({"engine": "vision", "base_url": ep.url, "model": "doc-model"})
        r = ingest.ingest(project)
        assert r.problems == []
        assert len(ep.calls) == 2 and ep.calls[0]["model"] == "doc-model"        # two pages of scan.pdf, none of the private one
        kinds = {d.doc_id: [f["kind"] for f in d.flags] for d in r.docs if d.doc_id.startswith("scan")}
        assert kinds == {"scan.pdf": ["read-by-ocr"], "scan-private.pdf": ["no-text-layer"]}
        res = parsecheck.run(project, engine="vision")
        assert res["ok"] and res["critical"] == 0 and res["engine"] == "vision"
        # a hosted parser gets only the documents the manifest marks "hosted"
        ep.calls.clear()
        m["documents"]["scan-private.pdf"]["ocr"] = "hosted"
        man.write_text(json.dumps(m), encoding="utf-8")
        project.data["ocr"]["hosted"] = True
        r = ingest.ingest(project)
        kinds = {d.doc_id: [f["kind"] for f in d.flags] for d in r.docs if d.doc_id.startswith("scan")}
        assert len(ep.calls) == 2 and kinds == {"scan.pdf": ["no-text-layer", "ocr-failed"], "scan-private.pdf": ["read-by-ocr"]}
    finally:
        ep.close()


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract is not installed here")
def test_tesseract_passes_the_parse_check(project, capsys):
    from arag import __main__ as cli
    assert cli.main(["parsecheck", "--engine", "tesseract", "--gate"]) == 0
    out = capsys.readouterr().out
    assert "0 critical error(s)" in out and "PASS" in out
