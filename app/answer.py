"""Answer generation. Default is extractive (quotes the policy, so it cannot invent facts).
LLM_PROVIDER=hf switches to a Hugging Face model with a context-only prompt and citation validation."""
import math
import re

from . import config
from .text import tokens, expand_query, sentences

NOT_FOUND = "I couldn't find this in the policy document. Please check with your insurer or TPA."

def _excerpt(text, n=320):
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"

_COVERAGE_Q = re.compile(r"\b(cover|covered|include|included|eligible|allowed|pay|payable)\b", re.I)
_DECIDING = re.compile(r"covered|only after|waiting period|not payable|unless|except", re.I)

def _score(sentence, heading, q_orig, q_all, coverage_q=False):
    st = tokens(sentence)
    if not st:
        return 0.0
    s, h = set(st), set(tokens(heading))
    base = 2 * len(s & q_orig) + len(s & q_all) + len(h & q_all)
    if coverage_q and _DECIDING.search(sentence) and base > 0:
        base += 2      # "is X covered?" is decided by conditions, so surface them
    return base / (len(st) ** 0.25)

def extractive_answer(question, hits):
    q_orig = set(tokens(question))
    q_all = set(tokens(expand_query(question)))
    cov_q = bool(_COVERAGE_Q.search(question))
    cands = []
    for h in hits[:3]:
        for i, s in enumerate(sentences(h.chunk["text"])):
            cands.append((_score(s, h.chunk["heading"], q_orig, q_all, cov_q), s, h.chunk, (h.chunk["page"], h.chunk["id"], i)))
    cands.sort(key=lambda x: -x[0])
    if not cands or cands[0][0] <= 0:
        return None
    best = cands[0][0]
    picked, seen = [], set()
    for sc, s, ch, pos in cands:
        if len(picked) == 3 or sc < 0.7 * best or s in seen:
            continue
        picked.append((pos, s, ch)); seen.add(s)
    picked = [(s, ch) for _, s, ch in sorted(picked, key=lambda x: x[0])]   # reading order
    text = " ".join(f"{s} [p.{ch['page']}]" for s, ch in picked)
    pages = []
    for _, ch in picked:
        if ch["page"] not in [c["page"] for c in pages]:
            pages.append({"page": ch["page"], "heading": ch["heading"], "excerpt": _excerpt(ch["text"])})
    return text, pages

_CITE = re.compile(r"\[p\.(\d+)\]")

def validate_citations(text, allowed_pages):
    """Drop citations that point to pages we never retrieved (hallucinated sources)."""
    bad = [int(p) for p in _CITE.findall(text) if int(p) not in allowed_pages]
    return _CITE.sub(lambda m: m.group(0) if int(m.group(1)) in allowed_pages else "", text), bad

def llm_answer(question, hits):
    from huggingface_hub import InferenceClient
    ctx = "\n\n".join(f"[p.{h.chunk['page']}] {h.chunk['text']}" for h in hits[:4])
    messages = [
        {"role": "system", "content": "You answer questions about a health insurance policy. Use ONLY the context. "
         "Cite every claim like [p.5]. If the context does not contain the answer, reply exactly: "
         + NOT_FOUND + " Never give medical advice. Keep it under 80 words."},
        {"role": "user", "content": f"Context:\n{ctx}\n\nQuestion: {question}"},
    ]
    out = InferenceClient(model=config.HF_MODEL, token=config.HF_TOKEN).chat_completion(
        messages=messages, max_tokens=300, temperature=0)
    return out.choices[0].message.content.strip()

def generate(question, hits):
    """Returns (answer_text, citations) or None when nothing usable was retrieved."""
    if config.LLM_PROVIDER == "hf" and config.HF_TOKEN:
        try:
            text = llm_answer(question, hits)
            allowed = {h.chunk["page"] for h in hits[:4]}
            text, _bad = validate_citations(text, allowed)
            used = sorted({int(p) for p in _CITE.findall(text)})
            by_page = {h.chunk["page"]: h.chunk for h in hits[:4]}
            return text, [{"page": p, "heading": by_page[p]["heading"], "excerpt": _excerpt(by_page[p]["text"])} for p in used]
        except Exception:
            pass  # fall back to extractive if the model call fails
    return extractive_answer(question, hits)
