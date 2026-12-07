import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("CARECOVER_DATA_DIR", BASE_DIR / "data"))
POLICY_DIR = DATA_DIR / "policies"
DB_PATH = Path(os.getenv("CARECOVER_DB", DATA_DIR / "carecover.db"))

TOP_K = int(os.getenv("TOP_K", "4"))
# Confidence gates (tuned on eval/eval_set.json, see README)
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.12"))        # below: "I couldn't find this"
REVIEW_SCORE = float(os.getenv("REVIEW_SCORE", "0.25"))  # below: answer + "needs review"
MIN_TERM_COVERAGE = float(os.getenv("MIN_TERM_COVERAGE", "0.5"))
REVIEW_TERM_COVERAGE = float(os.getenv("REVIEW_TERM_COVERAGE", "0.75"))

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "10"))
MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES", "200"))
MAX_QUESTION_CHARS = 500

# "extractive" (default, no API key, quotes the policy) or "hf" (Hugging Face LLM)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "extractive")
HF_MODEL = os.getenv("HF_MODEL", "meta-llama/Llama-3.1-8B-Instruct")
HF_TOKEN = os.getenv("HF_TOKEN")
# "tfidf" (default, offline) or "chroma" (sentence-transformers embeddings + ChromaDB)
RETRIEVER = os.getenv("RETRIEVER", "tfidf")
