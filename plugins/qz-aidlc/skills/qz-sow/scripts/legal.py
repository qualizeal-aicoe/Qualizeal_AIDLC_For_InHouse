"""Legal screen: a basic contract and AI-law check for what QualiZeal sends a client (a SOW, a proposal, an RFP answer).

    python legal.py FILE [--work W] [--kind sow|proposal] [--standards FILE] [--all]
    python legal.py FILE --work W --find "regex"
    python legal.py FILE --work W --decide ID --by "Name" --said "the person's own words"

No model reads the document: patterns do, and they print one screen. RED is decided by a named person before the
document goes out (or the text is fixed); AMBER is a question to answer or confirm; GREEN is in place. Every run
writes W/legal/screen.json and W/legal/legal-review.md, the record that goes to the team with the SOW.

It is a basic screen, not legal advice. It knows what law-register.json lists, as of the date in it; past that
file's review date it says so. A RED item it cannot judge goes to a named person, and to counsel when in doubt.
Exit code: 0 no open RED, 2 open RED, 1 an error.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REGISTER = HERE / "law-register.json"
NOT_ADVICE = "Basic screen, not legal advice: RED items go to a named person, and to counsel when in doubt."
NOT_A_PERSON = re.compile(r"\b(claude|assistant|agent|bot|model|gpt|copilot|ai|llm|system|automat\w*)\b", re.I)
NEG = re.compile(r"\b(no|not|never|without|cannot|neither|nor|nothing)\b[^.;]{0,30}$", re.I)
MONTH_DATE = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}\b"
                        r"|\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b\d{4}-\d{2}-\d{2}\b")
PLACEHOLDER = re.compile(r"Month\s+x+|<[^<>]{1,40}>|\[[^\]]{0,40}(?:date|MSA)[^\]]{0,40}\]|\bto be confirmed\b|\bTBD\b|\bXX\b", re.I)
AI = re.compile(r"\b(?:AI|ML|LLMs?|GenAI)\b|artificial intelligence|large language models?|\bgenerative\b|machine learning|\bagentic\b"
                r"|\bAI agents?\b|\bchatbots?\b|\blanguage models?\b|\bfoundation models?\b|\bthe assistant\b")
PERSONAL = re.compile(r"personal (?:data|information)|\bPII\b|personally identifiable|customer (?:data|records|names|details|contacts?)"
                      r"|employee (?:data|records)|member data|\bpatients?\b|\bPHI\b|protected health|medical records?|health (?:data|information)"
                      r"|cardholder|payment card|card numbers?|social security|\bSSNs?\b|biometric|dates? of birth|e-?mail addresses", re.I)
HEALTH = re.compile(r"\bpatients?\b|\bPHI\b|protected health|medical records?|health (?:data|information)|\bHIPAA\b", re.I)
CARD = re.compile(r"cardholder|payment card|card numbers?|\bPAN\b|\bPCI\b", re.I)
OFFSHORE = re.compile(r"\boffshore\b|\bIndia\b|\bHyderabad\b|\bBengaluru\b|\bBangalore\b|\bChennai\b|\bPune\b|\bNoida\b", re.I)
CERTS = {
    "ISO/IEC 27001": r"ISO(?:/IEC)?\s?27001", "ISO/IEC 27701": r"ISO(?:/IEC)?\s?27701", "ISO/IEC 42001": r"ISO(?:/IEC)?\s?42001",
    "ISO 9001": r"ISO\s?9001", "SOC 2": r"SOC\s?2(?:\s?Type\s?(?:II|I|1|2))?", "SOC 1": r"SOC\s?1(?:\s?Type\s?(?:II|I|1|2))?",
    "CMMI": r"CMMI(?:\s?(?:Level|ML)\s?\d)?", "TMMi": r"TMMi(?:\s?Level\s?\d)?", "HITRUST": r"HITRUST", "PCI DSS": r"PCI[- ]?DSS",
    "FedRAMP": r"FedRAMP", "Cyber Essentials": r"Cyber Essentials",
}
CLAIM_VERB = re.compile(r"\b(certif\w*|accredit\w*|compliant|attest\w*|audited|appraised|assessed at|achieved|we hold|holds|is a .{0,20}level)\b", re.I)


# ------------------------------------------------------------------------------------------------ reading
def read_text(path: Path) -> list[tuple[str, str]]:
    """(where, text) pairs: Word paragraphs and table rows, PDF lines, or text lines."""
    suf = path.suffix.lower()
    if suf == ".docx":
        from docx import Document
        d = Document(str(path))
        out = [(f"para {i}", p.text) for i, p in enumerate(d.paragraphs, 1) if p.text.strip()]
        for ti, t in enumerate(d.tables, 1):
            for ri, r in enumerate(t.rows, 1):
                out.append((f"table {ti} row {ri}", " | ".join(dict.fromkeys(c.text.replace("\n", " ") for c in r.cells))))
        return out
    if suf == ".pdf":
        if not shutil.which("pdftotext"):
            raise SystemExit("pdftotext is not on this machine: attach the .docx instead")
        txt = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, timeout=120).stdout
        out = []
        for pg, page in enumerate(txt.split("\f"), 1):
            out += [(f"page {pg}", ln.strip()) for ln in page.splitlines() if ln.strip()]
        return out
    if suf == ".pptx":
        from pptx import Presentation
        out = []
        for si, s in enumerate(Presentation(str(path)).slides, 1):
            for sh in s.shapes:
                if sh.has_text_frame and sh.text_frame.text.strip():
                    out.append((f"slide {si}", sh.text_frame.text))
        return out
    return [(f"line {i}", ln) for i, ln in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1) if ln.strip()]


def positions(text: str) -> dict:
    """The team's legal positions from its standards file: '## Legal positions' lines '- key: value'."""
    pos = {"certifications": [], "legal_deciders": []}
    sect = ""
    for ln in text.splitlines():
        if ln.startswith("## "):
            sect = ln[3:].strip().lower()
            continue
        m = re.match(r"\s*-\s*([a-z_]+)\s*:\s*(.+?)\s*$", ln)
        if not m or "<" in m.group(2):
            continue
        k, v = m.group(1), m.group(2)
        if "legal" in sect:
            if k == "certification":
                pos["certifications"].append([c.strip() for c in v.split("|")])
            elif k == "legal_decider":
                pos["legal_deciders"].append(v.split("|")[0].strip())
            else:
                pos[k] = v
        elif "standard values" in sect and k in ("payment_net_days", "next_ai_line", "next_ai_text"):
            pos[k] = v
    return pos


def standards_text(work: Path | None, given: Path | None) -> str:
    if given:
        return "\n".join(t for _, t in read_text(given))
    if work and (work / "inputs.json").exists():
        state = json.loads((work / "inputs.json").read_text(encoding="utf-8"))
        for r in state.get("records", []):
            if r.get("kind") == "standards" and r.get("text") and Path(r["text"]).exists():
                return Path(r["text"]).read_text(encoding="utf-8")
    return ""


# ------------------------------------------------------------------------------------------------ the screen
def _fid(level: str, key: str, snippet: str) -> str:
    h = hashlib.sha1(re.sub(r"\W+", " ", snippet.lower()).strip().encode()).hexdigest()[:4]
    return f"{'RED' if level == 'RED' else 'AMB' if level == 'AMBER' else 'OK'}-{key}-{h}"


def screen(path: Path, kind: str = "sow", std: str = "", today: dt.date | None = None) -> dict:
    reg = json.loads(REGISTER.read_text(encoding="utf-8"))
    today = today or dt.date.today()
    pos = positions(std)
    items = read_text(Path(path))
    text = "\n".join(t for _, t in items)
    low = text.lower()
    held = [c[0].lower() for c in pos["certifications"]]
    F: list[dict] = []

    def add(level, key, topic, why, ask="", where="", snippet=""):
        F.append({"id": _fid(level, key, snippet or key), "level": level, "topic": topic, "where": where,
                  "text": snippet.strip()[:140], "why": why, "ask": ask})

    def hits(rx, flags=re.I, negatable=False):
        rx = rx if isinstance(rx, re.Pattern) else re.compile(rx, flags)
        for where, t in items:
            for m in rx.finditer(t):
                if negatable and NEG.search(t[:m.start()]):
                    continue
                yield where, t, m

    def first(rx, flags=re.I):
        return next(hits(rx, flags), None)

    def sentence(t, m):
        a = max(t.rfind(". ", 0, m.start()), t.rfind("; ", 0, m.start()))
        b = min([x for x in (t.find(". ", m.end()), t.find("; ", m.end())) if x != -1] or [len(t)])
        return t[a + 1:b + 1].strip()

    # 1. risky promises, in any document
    risky = [
        ("guarantee", r"\bguarantee[sd]?\b", "a guarantee goes beyond the MSA's limits and is hard to defend",
         "Can this be worded as what we will do ('we will build and test X'), not a guarantee of the result?"),
        ("error-free", r"\b(?:error|bug|defect)[- ]free\b|\bzero (?:defects|errors|bugs)\b", "an outcome no test or AI work can promise",
         "Replace with the measurable commitment (for example, the defect severity levels we fix before release)."),
        ("hundred-pct", r"\b100\s?%\s*(?:accura\w*|uptime|availability|coverage|defect\w*|complian\w*|automation|detection|success)",
         "a 100% promise is breached by the first miss", "What figure can we stand behind, and how is it measured?"),
        ("accuracy-promise", r"\b(?:accuracy|precision|recall)\s+(?:of|at|above|over|≥|>=)?\s*\d{2,3}(?:\.\d+)?\s?%|\b\d{2,3}(?:\.\d+)?\s?%\s+(?:accura\w*|precision|recall)\b",
         "an AI accuracy figure in a contract becomes a promise", "Is this a target measured on agreed test data, or a promise? Say which, and how it is measured."),
        ("unlimited", r"\b(?:unlimited|uncapped)\s+(?:liability|indemnit\w*|damages)\b|\bwithout (?:any )?limit(?:ation)? (?:of|on) liability\b",
         "unlimited liability overrides the MSA's cap", "Remove it: liability follows the MSA."),
        ("penalty", r"\bliquidated damages\b|\bpenalt(?:y|ies)\b", "a penalty or liquidated damages clause needs leadership approval",
         "Who on our side approved a penalty, and is it capped?"),
        ("time-essence", r"\btime (?:is|shall be) of the essence\b", "makes any delay a breach", "Remove it, or name who approved it."),
        ("compliance-claim", r"\b(?:fully |100% )?(?:compliant|complies|in compliance) with\b|\bensures? (?:full )?compliance\b",
         "a compliance claim is a promise only a named person can make",
         "Say 'reviewed against' or 'designed to support', or name who confirms the claim and the evidence for it."),
    ]
    for key, rx, why, ask in risky:
        for where, t, m in hits(rx, negatable=True):
            add("RED", key, "risky promise", why, ask, where, sentence(t, m))
    for key, rx, why, ask in [
        ("service-credits", r"\bservice credits?\b", "service credits are a payment obligation", "Are service credits capped, and does the MSA allow them?"),
        ("indemnity", r"\bindemnif\w+|\bhold harmless\b", "indemnities belong in the MSA", "Does this match the MSA's indemnity, word for word?"),
        ("exclusivity", r"\bexclusivity\b|\bexclusive (?:provider|supplier|vendor|rights|partner)\b|\bnon[- ]?compete\b|\bmost[- ]favou?red\b",
         "exclusivity or a non-compete limits other business", "Who approved it, and for how long?"),
    ]:
        for where, t, m in hits(rx, negatable=True):
            add("AMBER", key, "contract term", why, ask, where, sentence(t, m))

    # 2. certification and compliance claims, against the team's list
    for cert, rx in CERTS.items():
        for where, t, m in hits(rx):
            s = sentence(t, m)
            verb = CLAIM_VERB.search(s)
            if not verb or re.search(r"\bnot (?:a |an )?" + re.escape(verb.group(0)), s, re.I):
                continue
            if any(cert.lower() in h or h in cert.lower() for h in held):
                add("GREEN", "cert-held", "claims", f"{cert} is on the team's list of certifications held", where=where, snippet=s)
            else:
                add("RED", "cert-claim", "claims", f"{cert} is claimed but is not on the team's list of certifications held",
                    f"Does QualiZeal hold {cert} today? If yes, add it to the standards file's Legal positions with the certificate "
                    "number and expiry; if no, the claim goes.", where, s)
    for where, t, m in hits(r"\b(?:we are|QualiZeal is)\s+(?:an?\s+)?(?:certified|accredited)\b"):
        if not any(re.search(rx, t) for rx in CERTS.values()):
            add("RED", "cert-claim", "claims", "a certification claim without naming what is certified",
                "Which certification, held today, with what evidence?", where, sentence(t, m))

    # 3. SOW contract basics (a SOW sits under the MSA; the risk is what the SOW adds or leaves open)
    if kind == "sow":
        msa = [(w, t, m) for w, t, m in hits(r"Master Services Agreement|\bMSA\b", flags=0)]
        if not msa:
            add("RED", "msa", "contract basics", "no Master Services Agreement (MSA) named: the SOW has no contract terms behind it",
                "Which MSA does this SOW sit under, and of what date?")
        else:
            windows = [t[m.start():m.start() + 160] for _, t, m in msa]
            hole = next(((w, t, m) for (w, t, m), win in zip(msa, windows) if PLACEHOLDER.search(win)), None)
            if hole:
                add("RED", "msa-date", "contract basics", "the MSA date is a placeholder", "What is the MSA's date?", hole[0], sentence(hole[1], hole[2]))
            elif any(MONTH_DATE.search(win) for win in windows):
                add("GREEN", "msa", "contract basics", "MSA named with its date")
            else:
                add("AMBER", "msa-date", "contract basics", "MSA named without a date", "What is the MSA's date?")
        basics = [
            ("precedence", r"(?:in the event of|in case of) (?:a |any )?conflict|take[s]? precedence|shall (?:prevail|govern)|order of precedence",
             "which document wins in a conflict", "Does the MSA say it prevails over a SOW? If not, add: 'If this SOW and the MSA conflict, the MSA prevails.'"),
            ("out-of-scope", r"\bout of scope\b", "what is out of scope", "List what is out of scope."),
            ("change", r"change request|change control|change management", "how changes are agreed", "Add the change request process."),
            ("payment", r"\bnet\s?(?:payment terms:?\s*)?\d{1,3}\b|\bwithin\s+\w*\s?\(?\d+\)?\s+days\b", "payment days", "What are the payment terms?"),
            ("tax", r"\btax(?:es)?\b", "taxes", "Are prices exclusive of taxes? Say so."),
            ("termination", r"\bterminat\w+|\bcancell?ation\b", "termination or cancellation", "Termination follows the MSA? Confirm work done to date is paid."),
            ("client-duties", r"client'?s? responsibilit\w+|\bdependenc\w+", "what the client provides, and relief when it is late",
             "List the client's responsibilities and dependencies."),
            ("pre-existing", r"proprietary assets|pre[- ]existing|background (?:IP|intellectual property)|retains? (?:all )?(?:ownership|rights)|before this SoW remains? QualiZeal'?s",
             "our pre-existing materials stay ours", "Add: materials QualiZeal had before this SOW remain QualiZeal's; the client gets a licence to use them in the deliverables."),
        ]
        for key, rx, what, ask in basics:
            if first(rx):
                add("GREEN", key, "contract basics", f"{what}: in place")
            else:
                add("AMBER", key, "contract basics", f"{what}: not found", ask)
        if first(r"\baccept\w*|\bsign[- ]?off\b"):
            if first(r"deemed (?:to be )?accepted|deemed acceptance|within\s+\w*\s?\(?\d+\)?\s+(?:business |working )?days?\b.{0,60}(?:accept|sign[- ]?off|review|reject)"):
                add("GREEN", "acceptance", "contract basics", "acceptance with a review window")
            else:
                add("AMBER", "acceptance", "contract basics", "acceptance without a review window",
                    "Add a window: a deliverable not rejected in writing within N business days is accepted.")
        else:
            add("AMBER", "acceptance", "contract basics", "no acceptance terms", "How does the client accept each deliverable, and within how many days?")
        nd = pos.get("payment_net_days")
        found = re.search(r"\bnet\s?(?:payment terms:?\s*)?(\d{1,3})\b", text, re.I)
        if nd and found and found.group(1) != str(nd).split()[0]:
            add("AMBER", "payment-days", "contract basics", f"Net {found.group(1)} here; the team's standard is {nd}",
                "Who agreed the different payment days?", snippet=found.group(0))
        law = re.search(r"governed by (?:and construed in accordance with )?the laws? of (?:the State of )?([A-Z][A-Za-z]+(?: [A-Z][a-z]+)?)", text)
        if law and pos.get("governing_law") and law.group(1).lower() not in pos["governing_law"].lower():
            add("AMBER", "governing-law", "contract basics", f"governing law {law.group(1)}; the team's position is {pos['governing_law']}",
                "Who agreed this governing law?", snippet=law.group(0))

        # 4. data in the work
        pd = first(PERSONAL)
        if pd:
            add("AMBER" if not first(r"data processing (?:agreement|addendum)|\bDPA\b|data protection (?:agreement|addendum|terms)") else "GREEN",
                "dpa", "data", "personal data in the work: which agreement covers it (the MSA's data terms or a data processing agreement)",
                "Will we handle personal data? If yes, name the agreement that covers it.", pd[0], sentence(pd[1], pd[2]))
            if not first(r"\bretain\w*|\bretention\b|\breturn (?:of |all )?(?:the )?(?:client'?s? )?data\b|\bdelet\w+ (?:of )?(?:the )?(?:client'?s? )?data\b|\bdestroy\w*"):
                add("AMBER", "retention", "data", "nothing says what happens to the client's data at the end",
                    "Add: client data is returned or deleted at the end of the engagement, on request.")
            if first(OFFSHORE) and not first(r"cross[- ]border|\btransfer\w*|standard contractual clauses|\bSCCs?\b|data residency|remains? in|stored in|hosted in"):
                add("AMBER", "transfer", "data", "personal data and offshore work: the cross-border transfer is not addressed. India's DPDP Act "
                    "section 17(1)(d) exempts most duties for data of people outside India processed under a foreign contract; security safeguards still apply",
                    "Will personal data leave the client's environment? If yes, which transfer terms cover it?")
            hh = first(HEALTH)
            if hh and not first(r"business associate|\bBAA\b"):
                add("RED", "phi", "data", "health data in the work without a business associate agreement (BAA)",
                    "Will we see protected health information? If yes, a BAA is signed before work starts.", hh[0], sentence(hh[1], hh[2]))
            cc = first(CARD)
            if cc:
                add("AMBER", "pci", "data", "card data in the work: PCI DSS scope", "Who carries PCI DSS scope for the systems we touch?",
                    cc[0], sentence(cc[1], cc[2]))

    # 5. AI in the work
    ai = first(AI, flags=0)
    eu = reg["laws"]["eu_ai_act"]["dates"]
    if ai:
        for key, rx in reg["keywords"]["prohibited"].items():
            for where, t, m in hits(rx):
                add("RED", f"aiact-ban-{key}", "AI law", "possible banned practice under EU AI Act Article 5: " + reg["ai_act"]["prohibited"][key],
                    "Stop: is this part of the system? If yes, the work cannot go ahead in this form.", where, sentence(t, m))
        for key, rx in reg["keywords"]["annex_iii"].items():
            for where, t, m in hits(rx):
                add("RED", f"aiact-high-{key}", "AI law", "possible high-risk area under EU AI Act Annex III: " + reg["ai_act"]["annex_iii"][key]
                    + f" (high-risk duties from {eu['annex_iii']})",
                    "Does the AI make or shape decisions in this area? A named person records the class (in the Studio: qz aiact).",
                    where, sentence(t, m))
        add("AMBER", "eu-reach", "AI law", "the EU AI Act reaches the system when it is used in the EU or its output is used there",
            "Will this AI system, or its output, be used in the EU? If yes, record the EU AI Act class and our role (provider or deployer).")
        checks = [
            ("oversight", r"human[- ](?:in[- ]the[- ]loop|review|oversight|approval)|\bHITL\b|approval gates?|approved (?:and sent )?by (?:an?|the) (?:agent|person|human|reviewer)|reviewed (?:and approved )?by (?:a|the) (?:person|human|team|client)",
             "who reviews AI output before it is used", "Say who reviews and approves AI output before it is used."),
            ("no-accuracy-promise", r"probabilistic|may (?:be|contain|produce) (?:inaccurate|errors|mistakes)|can be wrong|not guaranteed|no guarantee|review\w* before (?:use|it is used|relying)",
             "AI output can be wrong; the client reviews it before relying on it", "Add one line: AI output can be wrong, and is reviewed before anyone relies on it."),
            ("model-contract", r"client[- ](?:procured|provided|owned)|procured by (?:the )?client|client'?s (?:own )?(?:account|subscription|tenant|licen[cs]e)|buys? the (?:hosting and )?AI services|third[- ]party (?:terms|licen[cs]e)",
             "who holds the contract with the AI model provider and pays for use", "Who holds the contract with the AI model provider, and who pays for usage?"),
            ("no-training", r"(?:not|never) (?:be )?used (?:to|for) train\w*|no training on|will not (?:be used to )?train|zero data retention",
             "client data is not used to train models", "Add: client data is not used to train AI models."),
            ("output-ip", r"(?:ownership|\bowns?\b|owned by|intellectual property|\bIP\b)[^.]{0,80}(?:output|deliverable|generated|work product|code|documents|builds? for)|(?:output|deliverables?|generated|work product)[^.]{0,80}(?:ownership|owned by|intellectual property|belong)",
             "who owns AI output and the deliverables", "Say who owns the deliverables and AI output (the MSA may already say)."),
        ]
        for key, rx, what, ask in checks:
            if first(rx):
                add("GREEN", key, "AI terms", f"{what}: in place")
            else:
                add("AMBER", key, "AI terms", f"{what}: not found", ask)
        tr = first(r"\bchatbots?\b|virtual assistant|conversational|customer[- ]facing|end[- ]users?|(?:generat|draft)\w* (?:by the assistant|(?:the )?(?:customer )?(?:images?|audio|video|content|text|updates?|replies|messages?|e-?mails?))|(?:updates?|replies|messages?|e-?mails?|content) (?:generated|drafted|written) by (?:the )?(?:assistant|AI|model|agent)")
        if tr:
            add("AMBER", "transparency", "AI law", f"people meeting the AI must be told, and generated content marked (EU AI Act Article 50, from {eu['transparency']}; "
                f"marking for systems already on the market by {eu['marking_legacy']})",
                "Will people outside the client's team see AI-generated content or talk to the AI? If yes, the disclosure and marking are in the design.",
                tr[0], sentence(tr[1], tr[2]))
        for key, rx in (("us_texas_traiga", r"\bTexas\b"), ("us_colorado_sb26_189", r"\bColorado\b")):
            st = first(rx, flags=0)
            if st:
                law = reg["laws"][key]
                add("AMBER", key.replace("_", "-"), "AI law", f"{law['name']}: {law['status']}", "Is the system used for people in that state? If yes, a named person reviews this law.",
                    st[0], sentence(st[1], st[2]))
    for where, t, m in hits(r"\b(?:NIST|ISO/IEC 42001|ISO/IEC 23894|OWASP)\b", flags=0):
        add("GREEN", "standards", "AI standards", "a standard is named without a certification claim", where=where, snippet=sentence(t, m))
        break

    # 6. the register itself
    if today > dt.date.fromisoformat(reg["review_by"]):
        add("AMBER", "register-stale", "this screen", f"the law register is as of {reg['as_of']} and was due for review on {reg['review_by']}",
            "Re-verify the dates this screen quotes before relying on them, and update law-register.json.")

    seen, out = set(), []
    for f in F:
        if f["id"] not in seen:
            seen.add(f["id"])
            out.append(f)
    return {"file": str(path), "kind": kind, "as_of": reg["as_of"], "review_by": reg["review_by"], "ai": bool(ai),
            "positions": pos, "findings": out, "covers": reg["covers"], "not_covered": reg["not_covered"]}


# ------------------------------------------------------------------------------------------------ decisions and the record
def legal_dir(work: Path | None, file: Path) -> Path:
    d = (work / "legal") if work else file.with_name(file.stem + ".legal")
    try:
        d.mkdir(parents=True, exist_ok=True)
    except OSError:                                   # the file sits in a folder we may not write to (an upload)
        d = Path.cwd() / (file.stem + ".legal")
        d.mkdir(parents=True, exist_ok=True)
    return d


def decisions(d: Path) -> dict:
    f = d / "decisions.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def apply(res: dict, dec: dict) -> dict:
    for f in res["findings"]:
        f["decision"] = dec.get(f["id"])
    res["open_red"] = [f for f in res["findings"] if f["level"] == "RED" and not f["decision"]]
    res["open_amber"] = [f for f in res["findings"] if f["level"] == "AMBER" and not f["decision"]]
    return res


def decide(d: Path, fid: str, by: str, said: str, pos: dict) -> str:
    """Record a person's decision on one finding. Refuses a decision with no person's name or words."""
    last = json.loads((d / "screen.json").read_text(encoding="utf-8")) if (d / "screen.json").exists() else {"findings": []}
    f = next((x for x in last["findings"] if x["id"] == fid), None)
    if not f:
        return f"No finding {fid} in the last screen. Run the screen first and use an id it printed."
    if f["level"] == "GREEN":
        return f"{fid} is already in place; nothing to decide."
    if not by.strip() or NOT_A_PERSON.search(by):
        return "A decision needs the name of the person who made it, not a tool's or an assistant's."
    if pos.get("legal_deciders") and not any(x.lower() in by.lower() or by.lower() in x.lower() for x in pos["legal_deciders"]):
        return f"{by} is not on the team's list of people who decide legal items ({', '.join(pos['legal_deciders'])})."
    if len(said.strip()) < 3:
        return "Record the person's own words with --said."
    dec = decisions(d)
    dec[fid] = {"by": by.strip(), "said": said.strip(), "at": dt.datetime.now().isoformat(timespec="minutes"),
                "level": f["level"], "text": f["text"] or f["why"], "register_as_of": last.get("as_of")}
    (d / "decisions.json").write_text(json.dumps(dec, indent=1, ensure_ascii=False), encoding="utf-8")
    return f"Recorded: {fid} decided by {by.strip()}."


def record(res: dict, d: Path) -> Path:
    f = d / "legal-review.md"
    n = {lv: sum(1 for x in res["findings"] if x["level"] == lv) for lv in ("RED", "AMBER", "GREEN")}
    L = [f"# Legal screen · {Path(res['file']).name}", "",
         f"Screened {dt.date.today().isoformat()} · {res['kind']} · law register as of {res['as_of']} (review by {res['review_by']})", "",
         f"**{len(res['open_red'])} RED open · {len(res['open_amber'])} AMBER open** · {n['RED']} RED, {n['AMBER']} AMBER, {n['GREEN']} GREEN in all", "",
         "| Id | Level | Topic | Where | Finding | Status |", "|---|---|---|---|---|---|"]
    for x in res["findings"]:
        dc = x.get("decision")
        status = f"decided by {dc['by']} ({dc['at'][:10]})" if dc else ("in place" if x["level"] == "GREEN" else "open")
        cell = (x["why"] + (f": “{x['text']}”" if x["text"] else "")).replace("|", "/")
        L.append(f"| {x['id']} | {x['level']} | {x['topic']} | {x['where'] or '-'} | {cell} | {status} |")
    decided = [x for x in res["findings"] if x.get("decision")]
    if decided:
        L += ["", "## Decisions, in the person's own words", ""]
        for x in decided:
            dc = x["decision"]
            L.append(f"- **{x['id']}** · {dc['by']} · {dc['at']}: “{dc['said']}”")
    L += ["", "## What this screen covers", ""] + [f"- {c}" for c in res["covers"]]
    L += ["", "## What it does not cover", ""] + [f"- {c}" for c in res["not_covered"]]
    L += ["", NOT_ADVICE, "This record stays inside QualiZeal; it is not sent to the client.", ""]
    f.write_text("\n".join(L), encoding="utf-8")
    return f


def run(file: Path, work: Path | None, kind: str, std: str, today: dt.date | None = None) -> dict:
    d = legal_dir(work, file)
    res = apply(screen(file, kind, std, today), decisions(d))
    (d / "screen.json").write_text(json.dumps({k: v for k, v in res.items() if k not in ("open_red", "open_amber")}, indent=1, ensure_ascii=False),
                                   encoding="utf-8")
    res["record"] = str(record(res, d))
    res["dir"] = str(d)
    return res


def _cut(s: str, n: int) -> str:
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0].rstrip(",;:(") + "…"


def summary(res: dict, show_all: bool = False, limit: int = 8) -> list[str]:
    n_green = sum(1 for x in res["findings"] if x["level"] == "GREEN")
    n_dec = sum(1 for x in res["findings"] if x.get("decision"))
    out = [f"Legal screen · {Path(res['file']).name} · {res['kind']} · law register as of {res['as_of']}",
           f"  RED {len(res['open_red'])} open · AMBER {len(res['open_amber'])} open · GREEN {n_green} · decided {n_dec}"]
    if res["open_red"]:
        out.append("RED (a named person decides before this goes out, or the text is fixed):")
        out += [f"  {x['id']:<26} {x['where'] or '':<10} {_cut(x['why'], 80)}" + (f" — “{_cut(x['text'], 56)}”" if x["text"] else "")
                for x in res["open_red"]]
    amb = res["open_amber"] if show_all else res["open_amber"][:limit]
    if amb:
        out.append("AMBER (answer or confirm):")
        out += [f"  {x['id']:<26} {_cut(x['why'], 100)}" for x in amb]
        if len(res["open_amber"]) > len(amb):
            out.append(f"  +{len(res['open_amber']) - len(amb)} more (--all)")
    asks = list(dict.fromkeys(x["ask"] for x in res["open_red"] + amb if x["ask"]))
    if asks:
        out.append("Ask in one message:")
        out += [f"  {i}. {a}" for i, a in enumerate(asks, 1)]
    out += [f"Record: {res['record']}", NOT_ADVICE]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Basic contract and AI-law screen for a client document. Not legal advice.")
    ap.add_argument("file", type=Path)
    ap.add_argument("--work", type=Path, help="the SOW work folder; the record goes to W/legal/")
    ap.add_argument("--kind", choices=("sow", "proposal"), help="sow (default for a file named *SOW*) or proposal (an RFP answer, a proposal, a deck)")
    ap.add_argument("--standards", type=Path, help="the team's standards file, when not found through the work folder")
    ap.add_argument("--find", help="print the document's lines matching this regex, and nothing else")
    ap.add_argument("--decide", metavar="ID", help="record a person's decision on one finding")
    ap.add_argument("--by", default="", help="with --decide: the name of the person who decided")
    ap.add_argument("--said", default="", help="with --decide: the person's own words")
    ap.add_argument("--all", action="store_true", help="print every open AMBER item")
    ap.add_argument("--today", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if not a.file.exists():
        print(f"No such file: {a.file}")
        return 1
    kind = a.kind or ("sow" if re.search(r"\bsow\b|statement[ _-]of[ _-]work", a.file.stem, re.I) or re.search(r"_SOW_", a.file.name) else "proposal")
    if a.find:
        rx = re.compile(a.find, re.I)
        lines = [f"{w}: {t[:200]}" for w, t in read_text(a.file) if rx.search(t)]
        print("\n".join(lines[:60]) + (f"\n+{len(lines) - 60} more" if len(lines) > 60 else ""))
        return 0
    std = standards_text(a.work, a.standards)
    if a.decide:
        print(decide(legal_dir(a.work, a.file), a.decide, a.by, a.said, positions(std)))
    today = dt.date.fromisoformat(a.today) if a.today else None
    res = run(a.file, a.work, kind, std, today)
    print("\n".join(summary(res, a.all)))
    return 2 if res["open_red"] else 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):              # a Windows pipe is cp1252 under -I; the report has ✓, · and quotes
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
