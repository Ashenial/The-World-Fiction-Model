from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List

from world_fiction_model.ai import AIModel


class FakeModel(AIModel):
    def generate(self, prompt: str) -> str:
        return f"FAKE_RESPONSE: {prompt[:80]}"


@dataclass
class FakeDocument:
    page_content: str
    metadata: dict[str, Any] = field(default_factory=dict)


class InMemoryVectorStore:
    def __init__(self) -> None:
        self._documents: List[FakeDocument] = []

    def add_documents(self, documents: List[Any]) -> None:
        for document in documents:
            metadata = getattr(document, "metadata", {}) or {}
            page_content = getattr(document, "page_content", "")
            self._documents.append(FakeDocument(page_content=page_content, metadata=metadata))

    def similarity_search(self, query: str, k: int = 4) -> List[FakeDocument]:
        normalized_query = query.strip()
        if not normalized_query:
            return self._documents[:k]

        matched = [
            document
            for document in self._documents
            if normalized_query in document.page_content
            or normalized_query in str(document.metadata)
        ]

        results = matched or self._documents
        return results[:k]

    def get(self) -> dict[str, list[Any]]:
        return {
            "documents": [document.page_content for document in self._documents],
            "metadatas": [document.metadata for document in self._documents],
        }

    def delete_collection(self) -> None:
        self._documents.clear()
