"""Retrieval over the shop's policy documents (app/knowledge/*.md).

Documents are split by `##` section, each chunk keeps a citable source (`file#section`),
chunks are embedded once, and a query returns the closest chunks above a similarity floor.
Below the floor the assistant must say it has no information instead of guessing.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from app.services.ai.embeddings import Embedder, cosine

KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "knowledge"


@dataclass(frozen=True)
class Chunk:
    source: str
    title: str
    text: str


def load_chunks(directory: Path = KNOWLEDGE_DIR) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in sorted(directory.glob("*.md")):
        content = path.read_text(encoding="utf-8")
        doc_title = re.search(r"^# (.+)$", content, re.M)
        doc = doc_title.group(1).strip() if doc_title else path.stem
        for match in re.finditer(r"^## (.+?)\n(.*?)(?=^## |\Z)", content, re.M | re.S):
            heading, body = match.group(1).strip(), " ".join(match.group(2).split())
            if body:
                chunks.append(Chunk(source=f"{path.stem}#{heading}", title=f"{doc} - {heading}", text=body))
    return chunks


class KnowledgeBase:
    def __init__(self, embedder: Embedder, chunks: list[Chunk] | None = None, min_score: float = 0.3):
        self.embedder = embedder
        self.chunks = chunks if chunks is not None else load_chunks()
        self.min_score = min_score
        # Embed title + text so a question about "bảo hành" matches the section titled that way.
        self._vectors = embedder.embed([f"{c.title}. {c.text}" for c in self.chunks]) if self.chunks else []

    def search(self, query: str, k: int = 3) -> list[tuple[Chunk, float]]:
        if not self.chunks or not query.strip():
            return []
        q = self.embedder.embed([query])[0]
        scored = sorted(((c, cosine(q, v)) for c, v in zip(self.chunks, self._vectors, strict=True)), key=lambda x: x[1], reverse=True)
        return [(c, round(s, 3)) for c, s in scored[:k] if s >= self.min_score]
