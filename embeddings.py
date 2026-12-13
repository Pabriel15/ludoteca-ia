"""Embeddings multilingües locales para RAG; no requieren una API de OpenAI."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Iterable

from fastembed import TextEmbedding
from langchain_core.embeddings import Embeddings


DEFAULT_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


class MultilingualFastEmbed(Embeddings):
    """Adaptador LangChain para generar vectores en CPU con FastEmbed."""

    def __init__(self, model_name: str) -> None:
        self.model = TextEmbedding(model_name=model_name)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self.model.embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return next(iter(self.model.query_embed(text))).tolist()


@lru_cache(maxsize=1)
def get_embeddings() -> MultilingualFastEmbed:
    model_name = os.getenv("EMBEDDING_MODEL", DEFAULT_MODEL)
    return MultilingualFastEmbed(model_name)


def as_vector(values: Iterable[float]) -> str:
    return "[" + ",".join(f"{float(value):.9f}" for value in values) + "]"
