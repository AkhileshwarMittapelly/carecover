import pytest
from app.guardrails import mask_pii, check_question

def test_masks_common_pii():
    t, found = mask_pii("My name is Ravi Kumar, call 9876543210, mail ravi@x.com, policy no ABC12345678")
    assert "Ravi" not in t and "9876543210" not in t and "ravi@x.com" not in t and "ABC12345678" not in t
    assert set(found) == {"NAME", "PHONE", "EMAIL", "POLICY_ID"}

def test_masks_aadhaar_and_pan():
    t, found = mask_pii("Aadhaar 1234 5678 9012 and PAN ABCDE1234F")
    assert set(found) == {"AADHAAR", "PAN"}

def test_leaves_policy_words_and_tollfree_alone():
    for s in ["What is the policy period?", "TPA helpline is 1800-000-0000", "Sum insured Rs 5,00,000"]:
        assert mask_pii(s) == (s, [])

@pytest.mark.parametrize("q", ["Should I take paracetamol for fever?", "What is the best treatment for diabetes?",
    "Do I have cancer if I feel a lump?", "Which doctor should I see?", "Can you recommend a good cardiologist?"])
def test_refuses_medical_advice(q):
    assert check_question(q)[1] == "medical_advice"

def test_emergency_gets_emergency_message():
    ok, reason, msg = check_question("I have chest pain")
    assert not ok and reason == "emergency" and "112" in msg

@pytest.mark.parametrize("q", ["Is knee surgery covered?", "Are diagnostic tests covered?", "How long do I have to submit documents?",
    "Does the policy cover diabetes treatment?", "Do I have coverage for dialysis?"])
def test_allows_coverage_questions(q):
    assert check_question(q)[0] is True
