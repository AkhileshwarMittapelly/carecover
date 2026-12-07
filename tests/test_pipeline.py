import pytest

def test_graph_is_used(engine):
    assert engine.graph is not None

def test_answer_has_page_citation(engine):
    r = engine.ask("sample-shield", "What is the room rent limit?")
    assert r["status"] == "answered" and "1 percent" in r["answer"]
    assert 6 in {c["page"] for c in r["citations"]} and "[p.6]" in r["answer"]

def test_abstains_when_not_in_policy(engine):
    r = engine.ask("sample-shield", "What is the capital of France?")
    assert r["status"] == "abstained" and r["citations"] == []

def test_refusal_skips_retrieval(engine):
    r = engine.ask("sample-shield", "Should I take paracetamol for fever?")
    assert r["status"] == "refused" and r["refusal_reason"] == "medical_advice" and r["citations"] == []

def test_pii_never_reaches_response_or_log(engine):
    r = engine.ask("sample-shield", "My name is Ravi Kumar, phone 9876543210. Is cataract surgery covered?")
    assert "Ravi" not in r["question_masked"] and "9876543210" not in r["question_masked"]
    blob = str(engine.qlog.stats())
    assert "Ravi" not in blob and "9876543210" not in blob

def test_low_confidence_is_flagged_for_review(engine):
    r = engine.ask("sample-shield", "What happens if my sum insured is exhausted?")
    assert r["status"] == "answered" and r["needs_review"] is True
    assert any(q["id"] == r["id"] for q in engine.qlog.review_queue())

def test_review_can_be_resolved(engine):
    r = engine.ask("sample-shield", "What happens if my sum insured is exhausted?")
    assert engine.qlog.resolve(r["id"], "ok") is True
    assert engine.qlog.resolve(r["id"], "again") is False

def test_claim_check_groups_clauses(engine):
    r = engine.claim("sample-shield", "knee replacement")
    cats = {c["category"] for c in r["claim"]["clauses"]}
    assert {"waiting", "limit"} <= cats and r["claim"]["status"] == "covered_with_conditions"

def test_claim_check_exclusion(engine):
    r = engine.claim("sample-shield", "IVF treatment")
    assert r["claim"]["status"] == "excluded" and r["claim"]["clauses"][0]["page"] == 7

def test_claim_check_unknown_treatment(engine):
    r = engine.claim("sample-shield", "acupuncture for pets")
    assert r["status"] == "abstained" and r["citations"] == []

def test_fallback_without_langgraph_matches(engine):
    from app.pipeline import Engine
    plain = Engine(engine.store, engine.qlog, use_graph=False)
    a, b = engine.ask("sample-shield", "Is IVF covered?"), plain.ask("sample-shield", "Is IVF covered?")
    assert a["answer"] == b["answer"] and a["status"] == b["status"]
