"""Policy registry (JSON on disk) and query log (SQLite). Only masked text is ever logged."""
import hashlib
import json
import re
import sqlite3
import time
from pathlib import Path

from . import config
from .ingest import ingest_pdf
from .retrieval import TfidfRetriever

SAMPLE_ID = "sample-shield"

class PolicyStore:
    def __init__(self, policy_dir=None):
        self.dir = Path(policy_dir or config.POLICY_DIR)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.policies, self._retrievers = {}, {}
        self.ensure_sample()
        for f in sorted(self.dir.glob("*.json")):
            d = json.loads(f.read_text())
            self.policies[d["id"]] = d

    def ensure_sample(self):
        if (self.dir / f"{SAMPLE_ID}.json").exists():
            return
        from .sample_policy import build
        pdf = self.dir / f"{SAMPLE_ID}.pdf"
        build(pdf)
        self._save(SAMPLE_ID, "Sample Shield Health Policy (fictional demo)", pdf, sample=True)

    def _save(self, pid, name, pdf, sample=False):
        pages, chunks = ingest_pdf(pdf, config.MAX_PDF_PAGES)
        doc = {"id": pid, "name": name, "pages": pages, "sample": sample,
               "chunks": [c.as_dict() for c in chunks]}
        (self.dir / f"{pid}.json").write_text(json.dumps(doc))
        self.policies[pid] = doc
        self._retrievers.pop(pid, None)
        return doc

    def add_pdf(self, data: bytes, filename: str):
        if not data.startswith(b"%PDF"):
            raise ValueError("That file is not a PDF.")
        if len(data) > config.MAX_UPLOAD_MB * 1024 * 1024:
            raise ValueError(f"File is larger than {config.MAX_UPLOAD_MB} MB.")
        pid = "up-" + hashlib.sha256(data).hexdigest()[:10]
        pdf = self.dir / f"{pid}.pdf"
        pdf.write_bytes(data)
        name = re.sub(r"[^\w .()-]", "", Path(filename or "policy").stem)[:80] or "Uploaded policy"
        try:
            return self._save(pid, name, pdf)
        except Exception:
            pdf.unlink(missing_ok=True)
            raise

    def get(self, pid):
        if pid not in self.policies:
            raise KeyError(pid)
        return self.policies[pid]

    def retriever(self, pid, expand=True):
        key = (pid, expand)
        if key not in self._retrievers:
            chunks = self.get(pid)["chunks"]
            if config.RETRIEVER == "chroma":
                from .retrieval import ChromaRetriever
                self._retrievers[key] = ChromaRetriever(chunks, collection=f"policy_{pid.replace('-', '_')}")
            else:
                self._retrievers[key] = TfidfRetriever(chunks, expand=expand)
        return self._retrievers[key]

    def listing(self):
        return [{"id": p["id"], "name": p["name"], "pages": p["pages"], "sample": p.get("sample", False)}
                for p in self.policies.values()]

class QueryLog:
    def __init__(self, path=None):
        path = Path(path or config.DB_PATH)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = str(path)
        with self._c() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS queries(
                id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, policy_id TEXT, mode TEXT,
                question TEXT, status TEXT, refusal_reason TEXT, top_score REAL, term_coverage REAL,
                needs_review INTEGER, review_state TEXT, review_note TEXT, pii TEXT, latency_ms REAL)""")

    def _c(self):
        c = sqlite3.connect(self.path)
        c.row_factory = sqlite3.Row
        return c

    def log(self, **r):
        with self._c() as c:
            cur = c.execute(
                "INSERT INTO queries(ts,policy_id,mode,question,status,refusal_reason,top_score,term_coverage,"
                "needs_review,review_state,pii,latency_ms) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (time.time(), r["policy_id"], r["mode"], r["question"], r["status"], r.get("refusal_reason"),
                 r.get("top_score"), r.get("term_coverage"), int(r["needs_review"]),
                 "open" if r["needs_review"] else None, ",".join(r.get("pii", [])), r["latency_ms"]))
            return cur.lastrowid

    def stats(self):
        with self._c() as c:
            g = lambda sql, *a: c.execute(sql, a).fetchone()[0]
            total = g("SELECT COUNT(*) FROM queries")
            by_status = {r["status"]: r["n"] for r in c.execute("SELECT status, COUNT(*) n FROM queries GROUP BY status")}
            reasons = {r["refusal_reason"]: r["n"] for r in c.execute(
                "SELECT refusal_reason, COUNT(*) n FROM queries WHERE refusal_reason IS NOT NULL GROUP BY refusal_reason")}
            lat = sorted(r[0] for r in c.execute("SELECT latency_ms FROM queries"))
            recent = [dict(r) for r in c.execute(
                "SELECT id, ts, mode, question, status, refusal_reason, top_score, needs_review, review_state, pii "
                "FROM queries ORDER BY id DESC LIMIT 15")]
            return {"total": total, "by_status": by_status, "refusal_reasons": reasons,
                    "needs_review_open": g("SELECT COUNT(*) FROM queries WHERE review_state='open'"),
                    "pii_masked_queries": g("SELECT COUNT(*) FROM queries WHERE pii != ''"),
                    "avg_top_score": g("SELECT ROUND(AVG(top_score),3) FROM queries WHERE top_score IS NOT NULL"),
                    "p50_latency_ms": round(lat[len(lat) // 2], 1) if lat else None, "recent": recent}

    def review_queue(self):
        with self._c() as c:
            return [dict(r) for r in c.execute(
                "SELECT id, ts, policy_id, mode, question, status, top_score, term_coverage "
                "FROM queries WHERE review_state='open' ORDER BY id DESC LIMIT 50")]

    def resolve(self, qid, note=""):
        with self._c() as c:
            cur = c.execute("UPDATE queries SET review_state='resolved', review_note=? WHERE id=? AND review_state='open'",
                            (note[:300], qid))
            return cur.rowcount > 0
