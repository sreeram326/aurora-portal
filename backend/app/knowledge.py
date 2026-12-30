"""Knowledge base + retrieval.

Offline demo mode: documents are chunked and indexed with a pure-Python
TF-IDF implementation (standard library only: math, re, collections) and
searched with cosine similarity. This stands in for text embeddings + a
vector database (FAISS/Chroma in the case study) so the project runs with
no API key, no large model downloads, and no compiled dependencies (it
installs cleanly on any Python version, including 3.14). The interface
(search(query) -> ranked chunks with source + score) is the same one an
embedding-based retriever would expose, so it can be swapped later.
"""
import math
import re
from collections import Counter
from pathlib import Path

from .db import connect

KB_DIR = Path(__file__).resolve().parent.parent / "knowledge_base"

# Common English stop words (removed before indexing, like standard
# TF-IDF vectorizers do).
STOP_WORDS = frozenset("""
a about above after again against all am an and any are as at be because
been before being below between both but by can could did do does doing
down during each few for from further had has have having he her here hers
herself him himself his how i if in into is it its itself just me more most
my no nor not now of off on once only or other our ours ourselves out over
own s same she should so some such t than that the their theirs them
themselves then there these they this those through to too under until up
very was we were what when where which while who whom why will with would
you your yours yourself yourselves
""".split())

_TOKEN_RE = re.compile(r"\b\w\w+\b")


# Light stemming + a few plain-language synonyms so natural questions
# ("library timings", "duplicate hall ticket cost", "scholarship last
# date") match the wording used in the official documents.
_SYNONYMS = {
    "timing": "open", "timings": "open", "close": "open", "closes": "open",
    "closing": "open", "cost": "pay", "price": "pay", "charge": "fee",
    "charges": "fee", "deadline": "before", "last": "", "date": "", "entha": "", "enti": "",
    "ga": "", "ki": "", "lo": "",
}


def _stem(word: str) -> str:
    word = _SYNONYMS.get(word, word)
    if len(word) > 4 and word.endswith("ies"):
        word = word[:-3] + "y"
    elif len(word) > 3 and word.endswith("es") and not word.endswith("ss"):
        word = word[:-2]
    elif len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        word = word[:-1]
    if len(word) > 5 and word.endswith("ing"):
        word = word[:-3]
    return word


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens (2+ chars), stop words removed, plus bigrams."""
    words = [_stem(w) for w in _TOKEN_RE.findall(text.lower())
             if w not in STOP_WORDS]
    words = [w for w in words if w]
    bigrams = [f"{a} {b}" for a, b in zip(words, words[1:])]
    return words + bigrams


def cosine_similarity(vec_a: dict, vec_b: dict) -> float:
    """Cosine similarity of two L2-normalized sparse vectors (dicts)."""
    if not vec_a or not vec_b:
        return 0.0
    if len(vec_a) > len(vec_b):
        vec_a, vec_b = vec_b, vec_a
    return sum(weight * vec_b.get(term, 0.0) for term, weight in vec_a.items())


class TfidfIndex:
    """Pure-Python TF-IDF: smoothed idf, raw term frequency, L2 norm."""

    def __init__(self, documents: list[str]):
        self.idf: dict[str, float] = {}
        doc_freq = Counter()
        tokenized = [Counter(tokenize(d)) for d in documents]
        for counts in tokenized:
            doc_freq.update(counts.keys())
        n_docs = len(documents)
        for term, df in doc_freq.items():
            self.idf[term] = math.log((1 + n_docs) / (1 + df)) + 1.0
        self.vectors = [self._vectorize_counts(c) for c in tokenized]

    def _vectorize_counts(self, counts: Counter) -> dict:
        vec = {t: c * self.idf[t] for t, c in counts.items() if t in self.idf}
        norm = math.sqrt(sum(w * w for w in vec.values()))
        if norm == 0:
            return {}
        return {t: w / norm for t, w in vec.items()}

    def vectorize(self, text: str) -> dict:
        """Vectorize new text in the index's vocabulary/idf space."""
        return self._vectorize_counts(Counter(tokenize(text)))


def chunk_text(title: str, text: str) -> list[dict]:
    """Split a document into sentence-level chunks (keeps citations precise)."""
    body = re.sub(r"^#.*$", "", text, flags=re.M).strip()
    # "Rs. 100" must not look like a sentence break to the splitter below.
    body = body.replace("Rs. ", "Rs\x00")
    sentences = [s.strip().replace("Rs\x00", "Rs. ")
                 for s in re.split(r"(?<=[.!?])\s+", body)
                 if len(s.strip()) > 15]
    # One sentence per chunk: pairing neighbours made answers carry an
    # irrelevant sentence (and sometimes bury the right one), which read
    # as inaccurate. A single official sentence is the precise answer.
    return [{"source": title, "text": s} for s in sentences]


class KnowledgeBase:
    def __init__(self):
        self.chunks: list[dict] = []
        self.index: TfidfIndex | None = None
        self.reload()

    def reload(self):
        chunks = []
        for path in sorted(KB_DIR.glob("*.md")):
            # A carried-over old folder may still contain the removed
            # facility's document; never index it again.
            if "hostel" in path.name.lower():
                continue
            text = path.read_text(encoding="utf-8")
            title = text.splitlines()[0].lstrip("# ").strip() if text.strip() else path.stem
            if "hostel" in title.lower():
                continue
            chunks.extend(c for c in chunk_text(title, text)
                          if "hostel" not in c["text"].lower())
        conn = connect()
        try:
            # Purge removed-facility documents persisted in old databases.
            conn.execute(
                "DELETE FROM documents WHERE lower(title) LIKE '%hostel%'"
                " OR lower(content) LIKE '%hostel%'")
            conn.commit()
            for row in conn.execute("SELECT title, content FROM documents"):
                chunks.extend(c for c in chunk_text(row["title"], row["content"])
                              if "hostel" not in c["text"].lower()
                              and "hostel" not in c["source"].lower())
        finally:
            conn.close()
        self.chunks = chunks
        self.index = TfidfIndex([c["text"] for c in chunks]) if chunks else None

    def vectorize(self, text: str) -> dict:
        """TF-IDF vector for arbitrary text (used by the semantic cache)."""
        return self.index.vectorize(text) if self.index else {}

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        if not self.chunks or self.index is None:
            return []
        q = self.index.vectorize(query)
        scores = [cosine_similarity(q, v) for v in self.index.vectors]
        # Exact phrase/number matches matter: "below 65 percent" must beat
        # the 65-75 condonation sentence, "more than three days" must beat
        # "up to three days".
        low = query.lower()
        for i, chunk in enumerate(self.chunks):
            text = chunk["text"].lower()
            for num in re.findall(r"\b\d+\b", low):
                if re.search(rf"\b{num}\b", text):
                    scores[i] += 0.06
            if "below" in low and "below" in text:
                for num in re.findall(r"below\s+(\d+)", low):
                    if f"below {num}" in text:
                        scores[i] += 0.25
            if ("more than" in low or "longer than" in low) and \
                    "longer than" in text:
                scores[i] += 0.25
            if "up to" in low and "up to" in text:
                scores[i] += 0.15
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
        return [{**self.chunks[i], "score": round(float(scores[i]), 3)}
                for i in ranked if scores[i] > 0.05]

    def documents(self) -> list[dict]:
        docs = {}
        for c in self.chunks:
            docs.setdefault(c["source"], []).append(c["text"])
        return [{"title": t, "chunks": len(v), "preview": " ".join(v)[:300]}
                for t, v in docs.items()]


kb = None


def get_kb() -> KnowledgeBase:
    global kb
    if kb is None:
        kb = KnowledgeBase()
    return kb
