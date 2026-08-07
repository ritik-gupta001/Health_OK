"""
Health O.K. – RAG Pipeline
============================
Retrieval-Augmented Generation over trusted medical knowledge.
Sources: WHO, CDC, PubMed, Mayo Clinic content.

Adaptor Pattern: ChromaDB is wrapped behind a VectorStore interface
so it can be swapped for Pinecone/Weaviate without changing call sites.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import chromadb
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings

from backend.config.settings import get_settings
from backend.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()


# ---------------------------------------------------------------------------
# Domain Types
# ---------------------------------------------------------------------------

@dataclass
class RetrievedChunk:
    content: str
    source: str
    score: float
    metadata: dict[str, Any]


# ---------------------------------------------------------------------------
# VectorStore Abstraction (Adapter Pattern)
# ---------------------------------------------------------------------------

class VectorStore(ABC):
    """Abstract interface for any vector store backend."""

    @abstractmethod
    async def similarity_search(
        self, query: str, k: int = 5, filters: dict | None = None
    ) -> list[RetrievedChunk]:
        ...

    @abstractmethod
    async def add_documents(self, documents: list[Document]) -> list[str]:
        ...


class ChromaVectorStore(VectorStore):
    """
    ChromaDB vector store adapter.
    Uses OpenAI text-embedding-3-small for production-quality embeddings.
    """

    def __init__(self) -> None:
        self._store = None
        try:
            self._embeddings = OpenAIEmbeddings(
                model=settings.llm.embedding_model,
                api_key=settings.llm.openai_api_key.get_secret_value(),
            )
            self._client = chromadb.HttpClient(
                host=settings.chroma.host,
                port=settings.chroma.port,
            )
            self._store = Chroma(
                client=self._client,
                collection_name=settings.chroma.collection_name,
                embedding_function=self._embeddings,
            )
        except Exception as exc:
            logger.warning("chroma_init_warning", error=str(exc))
            self._store = None

    async def similarity_search(
        self, query: str, k: int = 5, filters: dict | None = None
    ) -> list[RetrievedChunk]:
        """Retrieve top-k semantically relevant document chunks."""
        if not self._store:
            logger.info("rag_vector_store_bypassed_or_unreachable")
            return []
        try:
            results = await self._store.asimilarity_search_with_score(
                query=query,
                k=k,
                filter=filters,
            )
            chunks = []
            for doc, score in results:
                chunks.append(
                    RetrievedChunk(
                        content=doc.page_content,
                        source=doc.metadata.get("source", "Unknown"),
                        score=float(score),
                        metadata=doc.metadata,
                    )
                )
            logger.info("rag_retrieval_success", query_len=len(query), chunks=len(chunks))
            return chunks
        except Exception as exc:
            logger.error("rag_retrieval_failed", error=str(exc))
            return []

    async def add_documents(self, documents: list[Document]) -> list[str]:
        """Index a batch of medical documents."""
        try:
            ids = await self._store.aadd_documents(documents)
            logger.info("rag_documents_indexed", count=len(ids))
            return ids
        except Exception as exc:
            logger.error("rag_indexing_failed", error=str(exc))
            return []


# ---------------------------------------------------------------------------
# RAG Service
# ---------------------------------------------------------------------------

class RAGService:
    """
    Orchestrates retrieval and context building for medical queries.
    Never fabricates citations — only returns grounded content.
    """

    # Minimum similarity score to include a chunk (tune per deployment)
    _MIN_SCORE: float = 0.7

    def __init__(self, vector_store: VectorStore) -> None:
        self._store = vector_store

    async def retrieve_context(
        self,
        query: str,
        k: int | None = None,
    ) -> tuple[str, list[RetrievedChunk]]:
        """
        Retrieve relevant medical context for a query.

        Returns:
            (formatted_context_string, source_chunks)
        """
        top_k = k or settings.app.rag_top_k
        chunks = await self._store.similarity_search(query, k=top_k)

        # Filter by minimum relevance score
        relevant = [c for c in chunks if c.score >= self._MIN_SCORE]

        if not relevant:
            logger.warning("rag_no_relevant_context", query_preview=query[:80])
            return "", []

        # Build formatted context block for the LLM prompt
        context_parts: list[str] = []
        for i, chunk in enumerate(relevant, start=1):
            context_parts.append(
                f"[Source {i}: {chunk.source}]\n{chunk.content}"
            )

        context = "\n\n---\n\n".join(context_parts)
        return context, relevant

    async def build_rag_prompt(
        self,
        query: str,
        base_prompt: str,
    ) -> tuple[str, list[RetrievedChunk]]:
        """
        Augments a base prompt with retrieved medical context.
        If no context found, the prompt signals the LLM it must not speculate.
        """
        context, chunks = await self.retrieve_context(query)

        if not chunks:
            augmented = (
                base_prompt
                + f"\n\nUser Query: {query}\n\n"
                "IMPORTANT: No relevant medical knowledge was retrieved for this query. "
                "Do NOT speculate or fabricate information. "
                "Politely inform the user that you cannot provide a reliable answer "
                "and recommend consulting a healthcare professional."
            )
        else:
            augmented = (
                base_prompt
                + f"\n\nRelevant Medical Knowledge:\n{context}\n\n"
                f"User Query: {query}\n\n"
                "IMPORTANT: Answer ONLY based on the provided medical knowledge above. "
                "Cite sources as [Source N] in your response. "
                "Do NOT add information not present in the retrieved context."
            )

        return augmented, chunks


def get_rag_service() -> RAGService:
    """Dependency injection factory."""
    return RAGService(vector_store=ChromaVectorStore())
