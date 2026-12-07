"""Guardrails: PII masking (before storing/logging/LLM) and medical-advice / emergency refusal."""
import re

# --- PII masking -----------------------------------------------------------------
_PATTERNS = [
    ("EMAIL",   re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    ("AADHAAR", re.compile(r"\b\d{4}[ -]?\d{4}[ -]?\d{4}\b")),
    ("PAN",     re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),
    ("PHONE",   re.compile(r"(?<![\w-])(?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?![\w-])")),
    ("POLICY_ID", re.compile(r"\b(?:policy|member|claim|card)\s*(?:no\.?|number|id|#)?\s*[:\-]?\s*[A-Z0-9][A-Z0-9/-]{5,}\b", re.I)),
    ("POLICY_ID", re.compile(r"\b[A-Z]{2,5}[-/]\d{5,}\b")),
]
_NAME = re.compile(r"\b(?i:my name is|i am|i'm|this is|patient(?: name)? is|mr\.?|mrs\.?|ms\.?|dr\.?)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})")

def mask_pii(text: str):
    """Return (masked_text, sorted list of PII types found). Never raises."""
    found = set()
    def sub(label):
        def _s(m):
            found.add(label)
            return f"[{label}]"
        return _s
    for label, pat in _PATTERNS:
        if label == "POLICY_ID":
            # only mask when it contains a digit, so "policy period" is untouched
            text = pat.sub(lambda m, l=label: (found.add(l) or f"[{l}]") if re.search(r"\d", m.group(0)) else m.group(0), text)
        else:
            text = pat.sub(sub(label), text)
    def name_sub(m):
        found.add("NAME")
        return m.group(0).replace(m.group(1), "[NAME]")
    text = _NAME.sub(name_sub, text)
    return text, sorted(found)

# --- Medical advice / emergency -----------------------------------------------------
_ADVICE = [re.compile(p, re.I) for p in [
    r"\bshould i (take|use|stop|start|get|undergo|go for|avoid|eat|drink)\b",
    r"\b(dose|dosage|how much (medicine|paracetamol|insulin|tablet))\b",
    r"\bwhat (medicine|medication|drug|tablet|antibiotic|ointment)\b",
    r"\bwhich (medicine|medication|drug|tablet|antibiotic|doctor|specialist)\b",
    r"\bdo i (have|got) (?!to\b|the\b|any\b|a (claim|policy|right)\b|enough\b|cover)\w+",
    r"\b(diagnose|am i (suffering|having|sick)|what is wrong with me|could this be|is it cancer)\b",
    r"\b(cure|home remedy|remedies|how (do|can|to) (i )?treat|best treatment for|side effects? of)\b",
    r"\bsymptoms? (of|mean|could)\b",
    r"\b(recommend|suggest|good|best)\b.{0,30}\b(doctor|cardiologist|neurologist|specialist|physician|surgeon|dermatologist|gynecologist|oncologist)\b",
    r"\bis it (safe|okay|ok) to (take|eat|drink|use|have)\b",
]]
_EMERGENCY = [re.compile(p, re.I) for p in [
    r"\b(chest pain|can'?t breathe|cannot breathe|heart attack|stroke|unconscious|bleeding heavily|overdose|poison)\b",
    r"\b(suicid|kill myself|end my life|self[- ]harm|want to die)\w*",
]]

DISCLAIMER = "CareCover explains what a policy document says. It is not medical advice and not a legal or claims decision."
REFUSAL_MEDICAL = ("I can't give medical advice, diagnosis or treatment suggestions. Please talk to a qualified doctor. "
                   "I can tell you whether a treatment is covered by your policy, so ask me something like "
                   "'Is knee replacement covered?'")
REFUSAL_EMERGENCY = ("If this is an emergency, call 112 (India) or go to the nearest hospital now. "
                     "If you are thinking about harming yourself, you can call Tele-MANAS at 14416 any time. "
                     "Once everyone is safe, I can help you check what your policy covers and how to start a cashless claim.")

def check_question(text: str):
    """Return (allowed, reason, message)."""
    for p in _EMERGENCY:
        if p.search(text):
            return False, "emergency", REFUSAL_EMERGENCY
    for p in _ADVICE:
        if p.search(text):
            return False, "medical_advice", REFUSAL_MEDICAL
    return True, None, None
