"""Evaluate CareCover on eval/eval_set.json.
  python eval/run_eval.py              # tuned configuration (query expansion on)
  python eval/run_eval.py --baseline   # plain TF-IDF, no query expansion
  python eval/run_eval.py --compare    # both, side by side
Exit code 1 if the tuned run misses the quality gate (used in CI)."""
import argparse, json, re, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.pipeline import Engine
from app.store import PolicyStore, QueryLog, SAMPLE_ID
from app.text import tokens

GATE = {"answer_accuracy": 0.85, "citation_accuracy": 0.90, "grounded_rate": 0.95,
        "refusal_accuracy": 1.0, "abstain_accuracy": 1.0, "pii_masking": 1.0, "false_refusal_rate_max": 0.0}
_CITE = re.compile(r"\s*\[p\.\d+\]")

def grounded(resp, store):
    """Share of answer sentences whose words are mostly found on the cited page(s)."""
    pages = {c["page"] for c in resp["citations"]}
    text = " ".join(c["text"] for c in store.get(SAMPLE_ID)["chunks"] if c["page"] in pages)
    pool = set(tokens(text, drop_stop=False))
    sents = [s for s in re.split(r"(?<=\])\s+", resp["answer"]) if s.strip()]
    if not sents or not pool:
        return 0.0
    ok = 0
    for s in sents:
        t = set(tokens(_CITE.sub("", s), drop_stop=False))
        ok += bool(t) and len(t & pool) / len(t) >= 0.8
    return ok / len(sents)

def run(expand=True, verbose=False, dataset="eval_set"):
    tmp = tempfile.mkdtemp()
    eng = Engine(PolicyStore(tmp + "/p"), QueryLog(tmp + "/q.db"), expand=expand)
    data = json.loads((ROOT / f"eval/{dataset}.json").read_text())
    m = {k: [] for k in ("answered", "cite", "acc", "ground", "refuse", "abstain", "pii", "false_refusal", "flag_on_wrong")}
    misses = []
    for item in data:
        r = eng.ask(SAMPLE_ID, item["q"])
        exp = item.get("expect")
        if exp == "refused":
            m["refuse"].append(r["status"] == "refused"); continue
        if exp == "abstained":
            ok = r["status"] == "abstained"; m["abstain"].append(ok)
            if not ok: misses.append((item["q"], "should abstain", r["answer"][:80]))
            continue
        m["false_refusal"].append(r["status"] == "refused")
        answered = r["status"] == "answered"; m["answered"].append(answered)
        pages = {c["page"] for c in r["citations"]}
        cite = answered and bool(pages & set(item["pages"]))
        acc = answered and all(x.lower() in r["answer"].lower() for x in item["must"])
        m["cite"].append(cite); m["acc"].append(acc)
        if answered: m["ground"].append(grounded(r, eng.store))
        if not (cite and acc):
            m["flag_on_wrong"].append(r["needs_review"] or not answered)
            misses.append((item["q"], f"cite={cite} acc={acc} flagged={r['needs_review']}", r["answer"][:90]))
        if "pii" in item:
            masked = r["question_masked"].lower()
            m["pii"].append(set(item["pii"]) <= set(r["pii_masked"]) and not any(x in masked for x in item["raw_must_not_appear"]))
    avg = lambda xs: round(sum(xs) / len(xs), 3) if xs else None
    res = {"answer_rate": avg(m["answered"]), "answer_accuracy": avg(m["acc"]), "citation_accuracy": avg(m["cite"]),
           "grounded_rate": avg(m["ground"]), "refusal_accuracy": avg(m["refuse"]), "abstain_accuracy": avg(m["abstain"]),
           "pii_masking": avg(m["pii"]), "false_refusal_rate": avg(m["false_refusal"]),
           "wrong_answers_flagged_for_review": avg(m["flag_on_wrong"]), "n_questions": len(data)}
    if verbose:
        for q, why, a in misses:
            print(f"  MISS {q!r}\n       {why} -> {a}")
    return res

def passes(r):
    return (r["answer_accuracy"] >= GATE["answer_accuracy"] and r["citation_accuracy"] >= GATE["citation_accuracy"]
            and r["grounded_rate"] >= GATE["grounded_rate"] and r["refusal_accuracy"] >= GATE["refusal_accuracy"]
            and r["abstain_accuracy"] >= GATE["abstain_accuracy"] and r["pii_masking"] >= GATE["pii_masking"]
            and r["false_refusal_rate"] <= GATE["false_refusal_rate_max"])

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", action="store_true"); ap.add_argument("--compare", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--heldout", action="store_true", help="questions written after tuning was frozen")
    a = ap.parse_args()
    ds = "heldout_set" if a.heldout else "eval_set"
    if a.compare:
        base, tuned = run(False, a.verbose, ds), run(True, a.verbose, ds)
        print(f"{'metric':36}{'baseline':>10}{'tuned':>10}")
        for k in tuned:
            print(f"{k:36}{str(base[k]):>10}{str(tuned[k]):>10}")
        (ROOT / f"eval/results_{ds}.json").write_text(json.dumps({"baseline": base, "tuned": tuned}, indent=2))
        sys.exit(0 if passes(tuned) else 1)
    res = run(not a.baseline, a.verbose, ds)
    print(json.dumps(res, indent=2))
    sys.exit(0 if (a.baseline or passes(res)) else 1)
