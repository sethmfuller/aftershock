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
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str):
            for m in re.findall(r"\d+(?:\.\d+)?", x):
                out.add(float(m))
    walk(obj)
    return out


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
    cleaned = re.sub(r"\b(19|20)\d{2}\b", "", text)  # years
    cleaned = re.sub(r"\b[A-Z][a-z]{2,8} \d{1,2}\b", "", cleaned)  # 'Aug 5'
    for m in re.findall(r"\d+(?:\.\d+)?", cleaned):
        v = float(m)
        if v <= 31 and v == int(v):
            continue  # small whole numbers (counts, days)
        if not any(abs(v - a) <= 0.051 for a in allowed):
            problems.append("number %s not in the evidence" % m)
    return problems


def explain(client, event, country, contributors, model=DEFAULT_MODEL):
    """Call the model once. Returns dict(status, label, text, cited_sources, problems, model, hash)."""
    evidence = build_evidence(event, country, contributors)
    h = evidence_hash(evidence, model)
    resp = client.messages.create(
        model=model,
        max_tokens=2000,
        system=SYSTEM,
        messages=[{"role": "user", "content": "Evidence (JSON):\n" + json.dumps(evidence, indent=1)}],
        output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
    )
    base = {"model": model, "hash": h, "label": None, "text": None, "cited_sources": []}
    if getattr(resp, "stop_reason", None) == "refusal":
        return {**base, "status": "rejected", "problems": ["model declined (refusal)"]}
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
