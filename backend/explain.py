"""Explain-the-move: short text for one country and one event, restricted to the evidence.

The model is given only: the country's measured moves, the biggest company contributors, and the
event's linked source TITLES (it has not read the articles). It must answer in a fixed JSON shape,
and its answer is then checked in code. Anything that fails a check is stored as rejected and
never shown. The three labels mean:
  likely cause   - a cited source title directly names the driver of this kind of move
  possible cause - a cited source title is consistent with the move but does not establish it
  no clear cause - the evidence does not say why
"""
import hashlib
import json
import re

from . import metrics

LABELS = ("likely cause", "possible cause", "no clear cause")
WINDOW = 0  # explanations describe the event-day move
DEFAULT_MODEL = "claude-opus-5-5"
# Opus 5.5 always thinks, and thinking counts toward max_tokens, so leave room for it.
MAX_TOKENS = 16000
EFFORT = "medium"  # the Opus 5.5 default, set explicitly so a default change cannot alter results

SYSTEM = """You write the 'why it moved' note for one country in a markets dashboard.

Use ONLY the evidence in the user message. You have not read the linked articles: you only have
their titles, outlets and dates. Rules:
- Every number you write must appear in the evidence (you may round to one decimal). Do not add
  outside facts, figures, names, dates or causes.
- Say what moved and by how much versus that country's normal daily swing, name the biggest
  contributors if given, then say what the cited sources suggest, if anything.
- Choose a label. 'likely cause' only if a cited source title directly names the driver of the
  move. 'possible cause' if a title is consistent with it but does not establish it. Otherwise
  'no clear cause', and say plainly that the evidence does not explain it.
- Contributions may not add up to the ETF move (timing and currency); do not claim they do.
- Mention timing only if the evidence's method note makes it relevant.
- 2 to 3 plain sentences. No hype, no advice, no predictions.
- cited_sources: indices of the sources you relied on (empty if none). A 'likely cause' or
  'possible cause' label requires at least one."""

SCHEMA = {
    "type": "object",
    "properties": {
        "label": {"type": "string", "enum": list(LABELS)},
        "text": {"type": "string"},
        "cited_sources": {"type": "array", "items": {"type": "integer"}},
    },
    "required": ["label", "text", "cited_sources"],
    "additionalProperties": False,
}


def build_evidence(event, country, contributors):
    """The complete, JSON-serialisable evidence for one (event, country). Nothing else reaches the model."""
    w = WINDOW
    z = country["z"][w]
    items = contributors.get("by_window", [[]])[w] if contributors.get("status") == "ok" else []
    return {
        "event": {"title": event["title"], "date": event["date"], "note": event.get("note")},
        "country": country["name"],
        "fund_used": country["etf"],
        "window": metrics.WINDOW_LABELS[w],
        "move_percent": None if country["moves"][w] is None else round(country["moves"][w], 2),
        "times_normal_daily_swing": None if z is None else round(z, 1),
        "typical_daily_swing_percent": None if country["vol"] is None else round(country["vol"], 2),
        "biggest_contributors": [
            {"name": i["name"], "weight_percent_of_fund": round(i["weight"], 1),
             "company_move_percent": round(i["move"], 1), "contribution_points": round(i["contribution"], 2)}
            for i in items],
        "contributors_caveat": contributors.get("detail") if items else None,
        "sources": [{"index": n, "outlet": s["outlet"], "title": s["title"], "date": s["date"]}
                    for n, s in enumerate(event.get("sources", []))],
        "method_note": "Countries are represented by US-listed ETFs, which trade in US hours. "
                       "Asian and European reactions can appear a day late or early.",
    }


def evidence_hash(evidence, model):
    blob = json.dumps({"e": evidence, "m": model, "s": SYSTEM}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def _numbers(obj):
    out = set()

    def walk(x):
        if isinstance(x, bool):
            return
        if isinstance(x, (int, float)):
            out.add(abs(float(x)))
        elif isinstance(x, dict):
            for k, v in x.items():
                if k != "index":  # source numbering, not a fact the text may quote
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str):
            # ISO dates would otherwise allow their month and day (e.g. 8 and 5) as values.
            for m in re.findall(r"\d+(?:\.\d+)?", re.sub(r"\b\d{4}-\d{2}-\d{2}\b", "", x)):
                out.add(float(m))
    walk(obj)
    return out


NUMBER = re.compile(r"\d+(?:\.\d+)?")
YEAR = re.compile(r"\b(19|20)\d{2}\b")
# 'Aug 5' or 'August 5', but not 'Aug 5.3' (a value after a month name is still checked).
MONTH_DATE = re.compile(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.? \d{1,2}\b(?!\.\d)")
# A number followed by one of these is a measurement and is always checked, however small.
UNIT_AFTER = re.compile(r"\s*(%|percent|per cent|percentage points?|points?|pts|x\b|times)", re.I)
SENTENCE_END = re.compile(r"[.!?;](?:\s|$)")
DOWN_WORDS = {"fell", "fall", "falls", "falling", "dropped", "drop", "drops", "declined", "decline", "declines",
              "slid", "slide", "slumped", "sank", "tumbled", "plunged", "plunge", "lost", "lose", "losing",
              "down", "lower", "weaker", "dragged", "subtracted", "subtracting", "retreated"}
UP_WORDS = {"rose", "rise", "rises", "rising", "gained", "gain", "gains", "climbed", "rallied", "jumped",
            "surged", "soared", "advanced", "up", "higher", "stronger", "added", "adding", "increased"}


def _signed_values(evidence):
    """[(abs value, sign)] for evidence numbers whose direction matters (moves, z, contributions)."""
    vals = [evidence.get("move_percent"), evidence.get("times_normal_daily_swing")]
    for c in evidence.get("biggest_contributors", []):
        vals += [c["company_move_percent"], c["contribution_points"]]
    return [(abs(v), 1 if v > 0 else -1) for v in vals if v]


def _unsigned_values(evidence):
    vals = [evidence.get("typical_daily_swing_percent")]
    vals += [c["weight_percent_of_fund"] for c in evidence.get("biggest_contributors", [])]
    return [v for v in vals if v is not None]


def _claimed_sign(text, start):
    """+1 or -1 if the words just before position `start` (same sentence) say up or down, else None."""
    before = text[:start]
    if before.endswith(("-", "−")):
        return -1
    if before.endswith("+"):
        return 1
    ends = list(SENTENCE_END.finditer(before))
    clause = before[ends[-1].end():] if ends else before
    for word in reversed(re.findall(r"[A-Za-z]+", clause)[-8:]):
        w = word.lower()
        if w in DOWN_WORDS:
            return -1
        if w in UP_WORDS:
            return 1
    return None


def _close(v, values):
    return any(abs(v - a) <= 0.051 for a in values)


def validate(result, evidence):
    """Return a list of problems with the model's answer (empty list = accepted)."""
    problems = []
    label, text, cited = result.get("label"), (result.get("text") or "").strip(), result.get("cited_sources")
    if label not in LABELS:
        problems.append("bad label")
    if not text:
        problems.append("empty text")
    n_src = len(evidence["sources"])
    if not isinstance(cited, list) or any((not isinstance(i, int)) or i < 0 or i >= n_src for i in cited):
        problems.append("cited source index out of range")
        cited = []
    if label in ("likely cause", "possible cause") and not cited:
        problems.append("%s with no cited source" % label)
    if label == "no clear cause" and cited:
        problems.append("'no clear cause' should not cite sources")
    allowed = _numbers(evidence)
    signed, unsigned = _signed_values(evidence), _unsigned_values(evidence)
    cleaned = MONTH_DATE.sub("", YEAR.sub("", text))
    for m in NUMBER.finditer(cleaned):
        v = float(m.group())
        is_measure = bool(UNIT_AFTER.match(cleaned, m.end()))
        if v <= 31 and v == int(v) and not is_measure:
            continue  # small whole numbers that are not measurements (counts, days)
        if not _close(v, allowed):
            problems.append("number %s not in the evidence" % m.group())
            continue
        # Direction: only for numbers that match a signed value and no unsigned one (so a
        # weight or normal swing that happens to equal a move is not misread).
        signs = {s for a, s in signed if abs(v - a) <= 0.051}
        if signs and not _close(v, unsigned):
            claimed = _claimed_sign(cleaned, m.start())
            if claimed is not None and claimed not in signs:
                problems.append("number %s has the wrong direction" % m.group())
    return problems


def explain(client, event, country, contributors, model=DEFAULT_MODEL):
    """Call the model once. Returns dict(status, label, text, cited_sources, problems, model, hash)."""
    evidence = build_evidence(event, country, contributors)
    h = evidence_hash(evidence, model)
    resp = client.messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        system=SYSTEM,
        messages=[{"role": "user", "content": "Evidence (JSON):\n" + json.dumps(evidence, indent=1)}],
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
    )
    base = {"model": model, "hash": h, "label": None, "text": None, "cited_sources": []}
    stop = getattr(resp, "stop_reason", None)
    if stop == "refusal":
        return {**base, "status": "rejected", "problems": ["model declined (refusal)"]}
    if stop == "max_tokens":
        return {**base, "status": "rejected", "problems": ["answer was cut off (max_tokens reached)"]}
    raw = next((b.text for b in resp.content if b.type == "text"), "")
    try:
        result = json.loads(raw)
    except json.JSONDecodeError:
        return {**base, "status": "rejected", "problems": ["response was not valid JSON"]}
    problems = validate(result, evidence)
    out = {**base, "label": result.get("label"), "text": result.get("text"),
           "cited_sources": result.get("cited_sources") or [], "problems": problems}
    out["status"] = "rejected" if problems else "ok"
    return out
