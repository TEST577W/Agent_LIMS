"""
进程内向量存储兜底实现。

当 Milvus 或其依赖不可用时，提供最小可用的知识库创建、文档导入与检索能力，
以便本地开发和前后端联调不会被基础设施直接阻塞。
"""

from __future__ import annotations

import math
from typing import Optional

from loguru import logger

from src.rag.document_processor.chunker import Chunk, ChunkType


class InMemoryVectorStore:
    """轻量级进程内向量存储。"""

    def __init__(self, config=None):
        self.config = config
        self._collections: dict[str, list[dict]] = {}

    def create_collection(self, kb_id: str) -> None:
        self._collections.setdefault(kb_id, [])
        logger.warning(f"使用进程内向量存储兜底模式: {kb_id}")

    def drop_collection(self, kb_id: str) -> None:
        self._collections.pop(kb_id, None)

    def insert_chunks(self, kb_id: str, chunks: list[Chunk], embeddings: list[list[float]]) -> int:
        if len(chunks) != len(embeddings):
            raise ValueError("chunks 和 embeddings 长度不一致")

        self._collections.setdefault(kb_id, [])
        for chunk, embedding in zip(chunks, embeddings):
            self._collections[kb_id].append({
                "chunk": chunk,
                "embedding": embedding,
            })
        return len(chunks)

    def delete_by_doc_id(self, kb_id: str, doc_id: str) -> int:
        items = self._collections.get(kb_id, [])
        remaining = [item for item in items if item["chunk"].metadata.get("doc_id") != doc_id]
        deleted_count = len(items) - len(remaining)
        self._collections[kb_id] = remaining
        return deleted_count

    def get_all_child_chunks(self, kb_id: str) -> list[Chunk]:
        items = self._collections.get(kb_id, [])
        return [item["chunk"] for item in items if item["chunk"].chunk_type == ChunkType.CHILD]

    def search(
        self,
        kb_id: str,
        query_vector: list[float],
        top_k: int = 20,
        filter_expr: str = "",
        output_fields: Optional[list[str]] = None,
    ) -> list[dict]:
        del filter_expr, output_fields

        items = self._collections.get(kb_id, [])
        ranked = []
        for item in items:
            chunk = item["chunk"]
            score = self._cosine_similarity(query_vector, item["embedding"])
            ranked.append({
                "chunk_id": chunk.chunk_id,
                "score": score,
                "content": chunk.content,
                "chunk_type": chunk.chunk_type.value,
                "parent_id": chunk.parent_id or "",
                "doc_id": chunk.metadata.get("doc_id", ""),
                "source": chunk.metadata.get("source", ""),
                "page_num": chunk.metadata.get("page_num", 0),
            })

        ranked.sort(key=lambda item: item["score"], reverse=True)
        return ranked[:top_k]

    def search_multi_kb(
        self,
        kb_ids: list[str],
        query_vector: list[float],
        top_k: int = 20,
        filter_expr: str = "",
    ) -> list[dict]:
        combined = []
        for kb_id in kb_ids:
            for result in self.search(kb_id, query_vector, top_k=top_k, filter_expr=filter_expr):
                result["kb_id"] = kb_id
                combined.append(result)

        combined.sort(key=lambda item: item["score"], reverse=True)
        return combined[:top_k]

    def get_parent_chunks(self, kb_id: str, parent_ids: list[str]) -> list[dict]:
        items = self._collections.get(kb_id, [])
        parent_id_set = set(parent_ids)
        results = []
        for item in items:
            chunk = item["chunk"]
            if chunk.chunk_id in parent_id_set:
                results.append({
                    "chunk_id": chunk.chunk_id,
                    "content": chunk.content,
                    "chunk_type": chunk.chunk_type.value,
                    "doc_id": chunk.metadata.get("doc_id", ""),
                    "source": chunk.metadata.get("source", ""),
                    "page_num": chunk.metadata.get("page_num", 0),
                })
        return results

    def get_collection_stats(self, kb_id: str) -> dict:
        return {
            "exists": kb_id in self._collections,
            "row_count": len(self._collections.get(kb_id, [])),
            "collection_name": kb_id,
        }

    @staticmethod
    def _cosine_similarity(left: list[float], right: list[float]) -> float:
        if not left or not right or len(left) != len(right):
            return 0.0

        numerator = sum(left_value * right_value for left_value, right_value in zip(left, right))
        left_norm = math.sqrt(sum(value * value for value in left))
        right_norm = math.sqrt(sum(value * value for value in right))
        if left_norm == 0 or right_norm == 0:
            return 0.0
        return numerator / (left_norm * right_norm)