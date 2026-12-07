"""Tiny text utilities shared by retrieval, answering and claim-check."""
import re

STOP = set("""a an the of to in on at for from by with and or if is are was were be been being it its this that these those
as but not no do does did can could should would may might will shall i my me we our you your he she they them their
what which who whom how when where why there here than then so such any all each per into over under about also
policy covered cover covers coverage claim please tell""".split())

# Words that say little about *what* the person is asking.
GENERIC = {"surgery", "treatment", "procedure", "operation", "hospital", "hospitalization", "therapy",
           "expense", "expenses", "charge", "charges", "benefit", "insurance", "insured", "include", "included"}

# Plain-language -> policy vocabulary (cheap stand-in for semantic search; swap in embeddings via RETRIEVER=chroma)
SYNONYMS = {
    "pregnancy": "maternity delivery", "pregnant": "maternity delivery", "childbirth": "maternity delivery",
    "baby": "newborn maternity", "delivery": "maternity", "csection": "caesarean maternity", "c-section": "caesarean maternity",
    "knee": "joint replacement", "hip": "joint replacement", "shoulder": "joint replacement",
    "ped": "pre-existing", "preexisting": "pre-existing", "diabetes": "pre-existing", "bp": "pre-existing", "hypertension": "pre-existing",
    "dentist": "dental", "teeth": "dental", "tooth": "dental",
    "fertility": "infertility ivf", "ivf": "infertility ivf",
    "lasik": "spectacles", "glasses": "spectacles", "eyeglasses": "spectacles",
    "plastic": "cosmetic", "nose": "cosmetic", "liposuction": "cosmetic",
    "bariatric": "obesity weight-loss", "weight": "obesity weight-loss",
    "opd": "out-patient consultations", "outpatient": "out-patient consultations",
    "alcohol": "alcohol drug abuse", "rehab": "alcohol drug abuse",
    "depression": "mental illness", "anxiety": "mental illness", "psychiatric": "mental illness",
    "ayurveda": "ayush", "homeopathy": "ayush", "homeopathic": "ayush",
    "ambulance": "ambulance", "cashless": "cashless tpa network", "reimbursement": "reimbursement documents",
    "bonus": "no-claim bonus", "ncb": "no-claim bonus", "switch": "portability", "transfer": "portability", "port": "portability",
    "refund": "free-look cancellation", "cancel": "cancellation refund",
    "checkup": "health check-up", "check-up": "health check-up",
    "dialysis": "day care dialysis", "chemo": "chemotherapy", "cancer": "chemotherapy radiotherapy",
    "cataract": "cataract", "eye": "cataract", "hernia": "hernia",
    "robotic": "modern robotic", "senior": "co-payment aged", "elderly": "co-payment aged", "older": "co-payment aged",
    "complaint": "grievance ombudsman", "grievance": "grievance ombudsman",
    "room": "room rent", "icu": "icu rent", "waiting": "waiting period",
    "adventure": "adventure sports", "skydiving": "adventure sports", "war": "war",
    "covid": "illness", "transplant": "organ donor", "kidney": "kidney stones organ donor",
    "home": "domiciliary", "domiciliary": "domiciliary home",
    "age": "aged adults proposed", "join": "proposed eligible", "abroad": "india territory", "overseas": "india territory", "foreign": "india territory",
    "exhausted": "restore benefit", "finished": "restore benefit", "late": "grace period renewal", "lapse": "grace period renewal", "renew": "renewal",
}

def stem(tok: str) -> str:
    if len(tok) > 5 and tok.endswith("ies"):
        return tok[:-3] + "y"
    for suf in ("ing", "ed", "es", "s"):
        if len(tok) > len(suf) + 3 and tok.endswith(suf) and not tok.endswith("ss"):
            return tok[: -len(suf)]
    return tok

_TOK = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

def tokens(text: str, drop_stop: bool = True):
    out = []
    for t in _TOK.findall(text.lower()):
        parts = [t] + (t.split("-") if "-" in t else [])
        for p in parts:
            if drop_stop and p in STOP:
                continue
            out.append(stem(p))
    return out

def expand_query(q: str) -> str:
    extra = []
    for t in _TOK.findall(q.lower()):
        if t in SYNONYMS:
            extra.append(SYNONYMS[t])
    return q + " " + " ".join(extra) if extra else q

def salient_terms(q: str):
    """Stemmed content words of the *original* question, excluding generic ones."""
    return {t for t in tokens(q) if t not in {stem(g) for g in GENERIC} and len(t) > 2}

SENT_SPLIT = re.compile(r"(?<=[.;])\s+|\s*\u2022\s*")

def sentences(text: str):
    return [s.strip() for s in SENT_SPLIT.split(text) if len(s.strip()) > 15]
