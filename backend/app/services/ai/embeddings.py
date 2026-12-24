"""Text embeddings behind one interface.

`OpenAIEmbedder` calls the embeddings API. `HashingEmbedder` is a deterministic local stand-in
(hashed bag of words, accents folded) so retrieval can be tested offline and in CI.
"""

import hashlib
import math
import re
import unicodedata
from typing import Any, Protocol


class Embedder(Protocol):
    name: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower()).replace("đ", "d")
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def _unit(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vector)) or 1.0
    return [v / norm for v in vector]


# Words that carry no meaning for retrieval (accents folded). Without this, "cửa hàng" or "chính sách"
# in any question would match every document.
STOPWORDS = set(
    "toi ban minh co khong la va cua cho voi thi ma nay do cac nhung duoc bi se da dang roi nhe a o "
    "may bao nhieu gi nao the sao khi neu hay hoac vao ra len xuong tai tu den trong ngoai "
    "cua hang shop chinh sach hom nay ngay mot hai".split()
)


class HashingEmbedder:
    name = "hashing"

    def __init__(self, dims: int = 512):
        self.dims = dims

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for text in texts:
            vector = [0.0] * self.dims
            words = [w for w in re.findall(r"[a-z0-9]+", normalize(text)) if w not in STOPWORDS]
            # unigrams + bigrams: "doi tra" scores higher than the two words apart
            for token in words + [f"{a} {b}" for a, b in zip(words, words[1:], strict=False)]:
                if len(token) < 2:
                    continue
                bucket = int(hashlib.md5(token.encode()).hexdigest(), 16) % self.dims
                vector[bucket] += 1.0
            out.append(_unit(vector))
        return out


class OpenAIEmbedder:
    name = "openai"

    def __init__(self, api_key: str, model: str = "text-embedding-3-small", client: Any = None):
        if client is None:
            from openai import OpenAI

            client = OpenAI(api_key=api_key, timeout=30, max_retries=2)
        self._client = client
        self._model = model

    def embed(self, texts: list[str]) -> list[list[float]]:
        response = self._client.embeddings.create(model=self._model, input=texts)
        return [_unit(list(item.embedding)) for item in response.data]


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))  # vectors are unit length
