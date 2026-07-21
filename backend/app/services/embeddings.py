"""Embedding provider abstraction.

PRD 19/24장은 Qwen3-Embedding-8B + PostgreSQL/pgvector 를 공식 스택으로 정의한다.
이 환경에는 GPU/모델 서빙 인프라가 없으므로, 동일한 인터페이스(embed(text) -> vector,
cosine 유사도 검색)를 유지하는 결정론적 HashingVectorizer 기반 임베딩으로 대체한다.
실제 배포 시 이 모듈만 Qwen3 API 호출로 교체하면 나머지 RAG 파이프라인은 변경이 필요 없다.
"""
import math

from sklearn.feature_extraction.text import HashingVectorizer

_VECTOR_DIM = 512
_vectorizer = HashingVectorizer(
    n_features=_VECTOR_DIM,
    alternate_sign=False,
    norm="l2",
    ngram_range=(1, 2),
    token_pattern=r"(?u)\b\w+\b",
)


def embed_text(text: str) -> list[float]:
    if not text or not text.strip():
        return [0.0] * _VECTOR_DIM
    vec = _vectorizer.transform([text])
    return vec.toarray()[0].tolist()


def embed_batch(texts: list[str]) -> list[list[float]]:
    return [embed_text(t) for t in texts]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)
