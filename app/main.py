from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config
from .pipeline import Engine
from .store import PolicyStore, QueryLog

app = FastAPI(title="CareCover", version="1.0.0",
              description="Health insurance policy assistant with citations and guardrails.")
store = PolicyStore()
qlog = QueryLog()
engine = Engine(store, qlog)

class AskIn(BaseModel):
    policy_id: str
    question: str = Field(min_length=3, max_length=config.MAX_QUESTION_CHARS)

class ClaimIn(BaseModel):
    policy_id: str
    treatment: str = Field(min_length=3, max_length=config.MAX_QUESTION_CHARS)

class ResolveIn(BaseModel):
    note: Optional[str] = ""

def _run(fn, policy_id, text):
    try:
        return fn(policy_id, text)
    except KeyError:
        raise HTTPException(404, "Unknown policy. Pick one from /api/policies.")

@app.get("/health")
def health():
    return {"ok": True, "graph": engine.graph is not None, "retriever": config.RETRIEVER, "llm": config.LLM_PROVIDER}

@app.get("/api/policies")
def policies():
    return store.listing()

@app.post("/api/policies/upload")
async def upload(file: UploadFile = File(...)):
    data = await file.read(config.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    try:
        doc = store.add_pdf(data, file.filename or "policy.pdf")
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"id": doc["id"], "name": doc["name"], "pages": doc["pages"]}

@app.post("/api/ask")
def ask(body: AskIn):
    return _run(engine.ask, body.policy_id, body.question)

@app.post("/api/claim-check")
def claim_check(body: ClaimIn):
    return _run(engine.claim, body.policy_id, body.treatment)

@app.get("/api/stats")
def stats():
    return qlog.stats()

@app.get("/api/review")
def review():
    return qlog.review_queue()

@app.post("/api/review/{qid}/resolve")
def resolve(qid: int, body: ResolveIn):
    if not qlog.resolve(qid, body.note or ""):
        raise HTTPException(404, "No open review item with that id.")
    return {"ok": True}

STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")

@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
