"""Claim-check: scan the whole policy for clauses that mention a treatment and group them
(excluded / waiting period / limit / covered). Rule-based on purpose, so every line is traceable to a page."""
import re

from .text import tokens, expand_query, salient_terms, sentences, GENERIC, stem

_GENERIC = {stem(g) for g in GENERIC}
EXCL = re.compile(r"\bnot covered\b|\bnot payable\b|\bare not\b|\bis not\b", re.I)
WAIT = re.compile(r"waiting period|continuous coverage|in force for|first \d+ days|moratorium", re.I)
LIMIT = re.compile(r"limited to|up to rs|co-?payment|up to \d+ percent|per eye|per joint|per delivery|percent of the sum insured|rs [\d,]{4,}", re.I)
COVER = re.compile(r"\bcovered\b|\bis covered\b|\bare covered\b", re.I)
EXCEPTION = re.compile(r"\bexcept\b|\bunless\b", re.I)
FACT = re.compile(r"\b\d+\s*(?:months?|days?|years?|percent)\b|Rs\s?[\d,]+", re.I)
ORDER = {"excluded": 0, "waiting": 1, "limit": 2, "covered": 3}
LABEL = {"excluded": "Excluded", "waiting": "Waiting period", "limit": "Limit or co-payment", "covered": "Covered"}

def _category(sentence, heading):
    h = heading.lower()
    if "exclusion" in h or EXCL.search(sentence):
        return "excluded"
    if "waiting" in h or WAIT.search(sentence):
        return "waiting"
    if "sub-limit" in h or LIMIT.search(sentence):
        return "limit"
    if COVER.search(sentence):
        return "covered"
    return None

def check(treatment: str, chunks, max_items: int = 6):
    orig = salient_terms(treatment)
    allt = {t for t in tokens(expand_query(treatment)) if t not in _GENERIC and len(t) > 2}
    items, seen = [], set()
    for ch in chunks:
        for s in sentences(ch["text"]):
            st = set(tokens(s))
            if not (len(st & orig) >= 1 or len(st & allt) >= 2):
                continue
            cat = _category(s, ch["heading"])
            if not cat or s in seen:
                continue
            seen.add(s)
            items.append({"category": cat, "label": LABEL[cat], "clause": s, "page": ch["page"],
                          "heading": ch["heading"], "has_exception": bool(EXCEPTION.search(s)),
                          "facts": FACT.findall(s), "_rank": len(st & orig) * 2 + len(st & allt)})
    items.sort(key=lambda i: (ORDER[i["category"]], -i["_rank"]))
    items = items[:max_items]
    for i in items:
        i.pop("_rank")
    cats = {i["category"] for i in items}
    if not items:
        status, headline = "not_found", "I couldn't find a clause about this in the policy."
    elif "excluded" in cats:
        exc = any(i["has_exception"] for i in items if i["category"] == "excluded")
        status = "excluded_with_exceptions" if exc else "excluded"
        headline = "Likely not covered" + (", except in the situations the clause lists." if exc else ".")
    elif cats & {"waiting", "limit"}:
        status, headline = "covered_with_conditions", "Likely covered, with conditions."
    else:
        status, headline = "covered", "Likely covered."
    facts = []
    for i in items:
        if i["category"] in ("waiting", "limit", "excluded"):
            facts += [f"{i['label'].lower()}: {f} (p.{i['page']})" for f in i["facts"]]
    summary = headline
    if facts:
        summary += " Key details: " + "; ".join(facts[:4]) + "."
    summary += " This is based on the policy wording only. The insurer makes the final decision on a claim."
    return {"status": status, "summary": summary, "clauses": items}
