"""Retrievers: offline TF-IDF (default) or ChromaDB + sentence-transformers (RETRIEVER=chroma)."""
from dataclasses import dataclass
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from .text import tokens, expand_query, salient_terms, stem, SYNONYMS, _TOK

@dataclass
class Hit:
    chunk: dict
    score: float

class TfidfRetriever:
    def __init__(self, chunks, expand: bool = True):
        self.chunks = chunks
        self.expand = expand
        docs = [f"{c['heading']} {c['heading']} {c['text']}" for c in chunks]  # heading counts double
        self.vec = TfidfVectorizer(analyzer=lambda t: tokens(t), sublinear_tf=True)
        self.matrix = self.vec.fit_transform(docs)

    def search(self, query: str, k: int = 4):
        q = expand_query(query) if self.expand else query
        qv = self.vec.transform([q])
        sims = (self.matrix @ qv.T).toarray().ravel()
        order = np.argsort(-sims)[:k]
        return [Hit(self.chunks[i], float(sims[i])) for i in order if sims[i] > 0]

class ChromaRetriever:
    """Semantic retrieval. Needs: pip install chromadb sentence-transformers"""
    def __init__(self, chunks, collection: str, embedding_function=None, persist_dir=None):
        import chromadb
        if embedding_function is None:
            from chromadb.utils import embedding_functions
            embedding_function = embedding_functions.SentenceTransformerEmbeddingFunction("all-MiniLM-L6-v2")
        client = chromadb.PersistentClient(path=str(persist_dir)) if persist_dir else chromadb.EphemeralClient()
        try:
            client.delete_collection(collection)
        except Exception:
            pass
        self.col = client.create_collection(collection, embedding_function=embedding_function,
                                            metadata={"hnsw:space": "cosine"})
        self.chunks = chunks
        self.col.add(ids=[str(c["id"]) for c in chunks],
                     documents=[f"{c['heading']}. {c['text']}" for c in chunks])

    def search(self, query: str, k: int = 4):
        res = self.col.query(query_texts=[expand_query(query)], n_results=min(k, len(self.chunks)))
        by_id = {str(c["id"]): c for c in self.chunks}
        return [Hit(by_id[i], max(0.0, 1.0 - d)) for i, d in zip(res["ids"][0], res["distances"][0])]

def term_coverage(query: str, hits) -> float:
    """Share of the question's salient words found in the top chunks (a word also counts if a synonym is)."""
    terms = salient_terms(query)
    if not terms:
        return 1.0
    pool = set()
    for h in hits[:3]:
        pool |= set(tokens(h.chunk["heading"] + " " + h.chunk["text"]))
    matched = set(t for t in terms if t in pool)
    for raw in _TOK.findall(query.lower()):
        t = stem(raw)
        if t in terms and t not in matched and raw in SYNONYMS and set(tokens(SYNONYMS[raw])) & pool:
            matched.add(t)
    return len(matched) / len(terms)
