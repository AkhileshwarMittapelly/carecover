"""The ask / claim-check pipelines. `ask` runs as a LangGraph state graph:
sanitize -> guard -> (refuse) | retrieve -> gate -> (abstain) | generate -> finalize."""
import time
from typing import Optional, TypedDict, Any

from . import config
from .answer import generate, NOT_FOUND
from .claim import check as claim_check
from .guardrails import mask_pii, check_question, DISCLAIMER
from .retrieval import term_coverage

class State(TypedDict, total=False):
    policy_id: str
    mode: str
    raw: str
    question: str
    pii: list
    refusal_reason: Optional[str]
    refusal_message: Optional[str]
    hits: Any
    top_score: float
    coverage: float
    status: str
    needs_review: bool
    answer: str
    citations: list
    claim: dict
    t0: float
    response: dict

class Engine:
    def __init__(self, store, qlog, expand: bool = True, use_graph: bool = True):
        self.store, self.qlog, self.expand = store, qlog, expand
        self.graph = self._build_graph() if use_graph else None

    # ---- nodes -------------------------------------------------------------------
    def sanitize(self, s: State):
        raw = (s["raw"] or "").strip()[: config.MAX_QUESTION_CHARS]
        masked, pii = mask_pii(raw)
        return {"question": masked, "pii": pii, "t0": s.get("t0") or time.perf_counter(), "needs_review": False}

    def guard(self, s: State):
        ok, reason, msg = check_question(s["question"])
        return {} if ok else {"status": "refused", "refusal_reason": reason, "refusal_message": msg}

    def retrieve(self, s: State):
        hits = self.store.retriever(s["policy_id"], self.expand).search(s["question"], config.TOP_K)
        return {"hits": hits, "top_score": hits[0].score if hits else 0.0,
                "coverage": term_coverage(s["question"], hits) if hits else 0.0}

    def gate(self, s: State):
        if not s["hits"] or s["top_score"] < config.MIN_SCORE or s["coverage"] < config.MIN_TERM_COVERAGE:
            return {"status": "abstained", "answer": NOT_FOUND, "citations": [], "needs_review": False}
        low = s["top_score"] < config.REVIEW_SCORE or s["coverage"] < config.REVIEW_TERM_COVERAGE
        return {"needs_review": low}

    def generate(self, s: State):
        if s["mode"] == "claim":
            res = claim_check(s["question"], self.store.get(s["policy_id"])["chunks"])
            weak = res["status"] == "not_found" or res["status"] == "excluded_with_exceptions"
            cites = [{"page": c["page"], "heading": c["heading"], "excerpt": c["clause"]} for c in res["clauses"]]
            return {"status": "answered" if res["clauses"] else "abstained", "claim": res, "answer": res["summary"],
                    "citations": cites, "needs_review": weak}
        out = generate(s["question"], s["hits"])
        if not out:
            return {"status": "abstained", "answer": NOT_FOUND, "citations": []}
        text, cites = out
        return {"status": "answered", "answer": text, "citations": cites}

    def finalize(self, s: State):
        ms = (time.perf_counter() - s["t0"]) * 1000
        status = s["status"]
        resp = {"status": status, "needs_review": bool(s.get("needs_review")), "mode": s["mode"],
                "question_masked": s["question"], "pii_masked": s["pii"], "disclaimer": DISCLAIMER,
                "answer": s.get("refusal_message") if status == "refused" else s.get("answer", NOT_FOUND),
                "citations": s.get("citations", []), "refusal_reason": s.get("refusal_reason"),
                "confidence": {"retrieval_score": round(s.get("top_score", 0.0), 3),
                               "term_coverage": round(s.get("coverage", 0.0), 2)}}
        if s.get("claim"):
            resp["claim"] = s["claim"]
        resp["id"] = self.qlog.log(policy_id=s["policy_id"], mode=s["mode"], question=s["question"], status=status,
                                   refusal_reason=s.get("refusal_reason"), top_score=s.get("top_score"),
                                   term_coverage=s.get("coverage"), needs_review=resp["needs_review"],
                                   pii=s["pii"], latency_ms=ms)
        return {"response": resp}

    # ---- wiring ------------------------------------------------------------------
    def _build_graph(self):
        try:
            from langgraph.graph import StateGraph, END
        except ImportError:
            return None
        g = StateGraph(State)
        for name in ("sanitize", "guard", "retrieve", "gate", "generate", "finalize"):
            g.add_node(name, getattr(self, name))
        g.set_entry_point("sanitize")
        g.add_edge("sanitize", "guard")
        g.add_conditional_edges("guard", lambda s: "finalize" if s.get("status") == "refused" else "retrieve",
                                {"finalize": "finalize", "retrieve": "retrieve"})
        g.add_edge("retrieve", "gate")
        g.add_conditional_edges("gate", lambda s: "finalize" if s.get("status") == "abstained" else "generate",
                                {"finalize": "finalize", "generate": "generate"})
        g.add_edge("generate", "finalize")
        g.add_edge("finalize", END)
        return g.compile()

    def _run(self, state: State):
        if self.graph is not None:
            return self.graph.invoke(state)["response"]
        for node in (self.sanitize, self.guard):
            state.update(node(state))
        if state.get("status") != "refused":
            state.update(self.retrieve(state)); state.update(self.gate(state))
            if state.get("status") != "abstained":
                state.update(self.generate(state))
        state.update(self.finalize(state))
        return state["response"]

    def ask(self, policy_id: str, question: str):
        self.store.get(policy_id)
        return self._run({"policy_id": policy_id, "mode": "ask", "raw": question, "t0": time.perf_counter()})

    def claim(self, policy_id: str, treatment: str):
        self.store.get(policy_id)
        return self._run({"policy_id": policy_id, "mode": "claim", "raw": treatment, "t0": time.perf_counter()})
