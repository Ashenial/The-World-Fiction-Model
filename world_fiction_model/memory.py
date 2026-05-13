from typing import Any, Callable, List, Optional

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_openai import OpenAIEmbeddings

from .config import settings


class MemorySystem:
    """Long-term memory system backed by a vector store."""

    def __init__(
        self,
        api_key: str = None,
        embeddings: Any = None,
        vectorstore: Any = None,
        vectorstore_factory: Optional[Callable[[], Any]] = None,
    ):
        self.api_key = api_key or settings.openai_api_key
        self.embeddings = embeddings

        if self.embeddings is None and vectorstore is None and vectorstore_factory is None:
            if self.api_key == "local":
                self.embeddings = HuggingFaceEmbeddings(
                    model_name="all-MiniLM-L6-v2"
                )
            else:
                self.embeddings = OpenAIEmbeddings(
                    api_key=self.api_key,
                    model=settings.openai_embedding_model,
                )

        if vectorstore is not None:
            self.vectorstore = vectorstore
            self._vectorstore_factory = vectorstore_factory or vectorstore.__class__
        else:
            self._vectorstore_factory = vectorstore_factory or self._build_default_vectorstore
            self.vectorstore = self._vectorstore_factory()

    def _build_default_vectorstore(self) -> Chroma:
        return Chroma(
            embedding_function=self.embeddings,
            collection_name=settings.memory_collection,
        )

    def add_memory(self, content: str, metadata: dict = None) -> str:
        if metadata is None:
            metadata = {}

        document = Document(page_content=content, metadata=metadata)
        self.vectorstore.add_documents([document])
        return "记忆添加成功"

    def search_memories(self, query: str, k: int = None) -> List[Document]:
        if k is None:
            k = settings.memory_k
        return self.vectorstore.similarity_search(query, k=k)

    def get_relevant_memories(self, context: str, k: int = 3) -> str:
        results = self.search_memories(context, k=k)
        if not results:
            return "无相关记忆"

        memory_summary = "相关记忆：\n"
        for index, result in enumerate(results, 1):
            memory_summary += f"{index}. {result.page_content}\n"
            if result.metadata:
                memory_summary += f"   元数据: {result.metadata}\n"

        return memory_summary

    def clear_memories(self) -> str:
        try:
            self.vectorstore.delete_collection()
        except Exception:
            pass

        self.vectorstore = self._vectorstore_factory()
        return "记忆已清空"

    def prune_memories(self, max_count: int = 100) -> str:
        try:
            all_docs = self.vectorstore.get()
            documents = all_docs.get("documents", [])
            metadatas = all_docs.get("metadatas", [])

            if len(documents) > max_count:
                recent_docs = documents[-max_count:]
                recent_metadatas = metadatas[-max_count:]

                self.clear_memories()

                for document, metadata in zip(recent_docs, recent_metadatas):
                    self.add_memory(document, metadata)

                return f"内存已清理，保留最近 {max_count} 条记忆"

            return "内存使用正常，无需清理"
        except Exception as error:
            return f"清理内存失败: {error}"

    def get_memory_stats(self) -> dict:
        try:
            all_docs = self.vectorstore.get()
            return {
                "total_memories": len(all_docs.get("documents", [])),
                "collection_name": settings.memory_collection,
            }
        except Exception as error:
            return {"error": str(error)}

    def add_plot_memory(self, plot: str, world: str, characters: List[str]) -> str:
        metadata = {
            "type": "plot",
            "world": world,
            "characters": characters,
            "category": "plot",
        }
        return self.add_memory(plot, metadata)

    def get_plot_memories(self, world: str, limit: int = 10) -> List[str]:
        query = f"世界：{world} 的情节"
        results = self.search_memories(query, k=limit)
        return [
            result.page_content
            for result in results
            if result.metadata.get("type") == "plot" and result.metadata.get("world") == world
        ]

    def get_character_memories(self, character_name: str, limit: int = 5) -> List[str]:
        query = f"人物：{character_name} 的相关事件"
        results = self.search_memories(query, k=limit)
        return [
            result.page_content
            for result in results
            if character_name in result.page_content
            or character_name in str(result.metadata.get("characters", []))
        ]

    def check_consistency(self, new_plot: str, world: str) -> str:
        del world
        relevant_memories = self.get_relevant_memories(new_plot, k=5)

        if "无相关记忆" in relevant_memories:
            return "没有发现冲突，情节与现有设定一致"

        return f"情节与现有记忆的一致性检查完成。\n相关记忆：\n{relevant_memories}"
