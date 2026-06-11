"""
Milvus 向量存储

企业级高并发向量数据库，支持：
- 分布式部署
- 连接池管理
- Parent-Child 索引结构
- 多知识库隔离（通过 Collection 分离）
- 元数据过滤
- 高性能 HNSW 索引
"""

import threading
import time
from typing import Optional

from loguru import logger

from src.rag.config import get_rag_config
from src.rag.document_processor.chunker import Chunk, ChunkType
from src.rag.vector_store.milvus_client_factory import create_milvus_client


class MilvusStore:
    """Milvus 向量存储"""

    def __init__(self, config=None):
        self.config = config or get_rag_config()
        self._backend = self.config.get("vector_store.backend", "milvus")
        self._collection_prefix = self.config.get("vector_store.collection_prefix", "rag_")
        self._index_type = self.config.get("vector_store.index_type", "HNSW")
        self._search_params = self.config.get("vector_store.search_params", {})
        self._dimension = self.config.get("embedding.dimension", 1024)
        self._client = None
        self._client_target = ""
        self._client_lock = threading.RLock()
        self._collection_lock = threading.RLock()

    # -------------------- 连接管理 --------------------
    def connect(self) -> None:
        """建立 Milvus 连接"""
        if self._client is not None:
            return

        with self._client_lock:
            if self._client is not None:
                return

            self._client, self._client_target = create_milvus_client(self.config)
            logger.info(f"Milvus 连接成功: {self._client_target}")

    def disconnect(self) -> None:
        """关闭连接"""
        if self._client:
            self._client.close()
            self._client = None
            logger.info("Milvus 连接已关闭")

    @property
    def client(self):
        """获取客户端（懒连接）"""
        if self._client is None:
            self.connect()
        return self._client

    # -------------------- Collection 管理 --------------------
    def _collection_name(self, kb_id: str) -> str:
        """根据知识库 ID 生成 Collection 名称"""
        return f"{self._collection_prefix}{kb_id}"

    def create_collection(self, kb_id: str) -> None:
        """
        为知识库创建 Collection

        使用 MilvusClient API 统一创建。
        """
        collection_name = self._collection_name(kb_id)

        with self._collection_lock:
            if self.client.has_collection(collection_name):
                logger.warning(f"Collection 已存在: {collection_name}")
                return

            from pymilvus import MilvusClient, DataType, prepare_index_params

            # 定义 schema
            schema = MilvusClient.create_schema(auto_id=False, enable_dynamic_field=False)
            schema.add_field(field_name="id", datatype=DataType.VARCHAR, max_length=64, is_primary=True)
            schema.add_field(field_name="vector", datatype=DataType.FLOAT_VECTOR, dim=self._dimension)
            schema.add_field(field_name="content", datatype=DataType.VARCHAR, max_length=8192)
            schema.add_field(field_name="chunk_type", datatype=DataType.VARCHAR, max_length=16)
            schema.add_field(field_name="parent_id", datatype=DataType.VARCHAR, max_length=64)
            schema.add_field(field_name="doc_id", datatype=DataType.VARCHAR, max_length=64)
            schema.add_field(field_name="source", datatype=DataType.VARCHAR, max_length=256)
            schema.add_field(field_name="page_num", datatype=DataType.INT64)
            schema.add_field(field_name="created_at", datatype=DataType.INT64)

            # 构建索引参数
            index_params = prepare_index_params()
            index_params.add_index(
                field_name="vector",
                index_type=self._index_type,
                metric_type="COSINE",
                params=self._get_index_params(),
            )

            try:
                self.client.create_collection(
                    collection_name=collection_name,
                    schema=schema,
                    index_params=index_params,
                    consistency_level="Bounded",
                )
            except Exception as exc:
                if self.client.has_collection(collection_name):
                    logger.warning(f"Collection 已被并发创建: {collection_name}")
                    return
                logger.error(f"Collection 创建失败: {collection_name}, error={exc}")
                raise

            logger.info(f"Collection 创建成功: {collection_name}")

    def drop_collection(self, kb_id: str) -> None:
        """删除知识库 Collection"""
        collection_name = self._collection_name(kb_id)
        if self.client.has_collection(collection_name):
            self.client.drop_collection(collection_name)
            logger.info(f"Collection 已删除: {collection_name}")

    def _get_index_params(self) -> dict:
        """获取索引参数（仅 params 部分）"""
        if self._index_type == "HNSW":
            return {
                "M": self.config.get("vector_store.hnsw.M", 16),
                "efConstruction": self.config.get("vector_store.hnsw.efConstruction", 256),
            }
        elif self._index_type == "IVF_FLAT":
            return {"nlist": 1024}
        else:
            return {}

    def _build_index_params(self) -> dict:
        """构建索引参数"""
        if self._index_type == "HNSW":
            return {
                "index_type": "HNSW",
                "metric_type": "COSINE",
                "params": {
                    "M": self.config.get("vector_store.hnsw.M", 16),
                    "efConstruction": self.config.get("vector_store.hnsw.efConstruction", 256),
                },
            }
        elif self._index_type == "IVF_FLAT":
            return {
                "index_type": "IVF_FLAT",
                "metric_type": "COSINE",
                "params": {"nlist": 1024},
            }
        else:
            return {
                "index_type": "AUTOINDEX",
                "metric_type": "COSINE",
            }

    # -------------------- 数据写入 --------------------
    def insert_chunks(
        self,
        kb_id: str,
        chunks: list[Chunk],
        embeddings: list[list[float]],
    ) -> int:
        """
        批量插入 chunks 及其向量

        Args:
            kb_id: 知识库 ID
            chunks: Chunk 列表
            embeddings: 对应的 embedding 向量列表

        Returns:
            成功插入的数量
        """
        if len(chunks) != len(embeddings):
            raise ValueError("chunks 和 embeddings 长度不一致")

        collection_name = self._collection_name(kb_id)

        # 确保 collection 存在
        if not self.client.has_collection(collection_name):
            self.create_collection(kb_id)

        # 构建插入数据
        data = []
        for chunk, emb in zip(chunks, embeddings):
            row = {
                "id": chunk.chunk_id,
                "vector": emb,
                "content": chunk.content,
                "chunk_type": chunk.chunk_type.value,
                "parent_id": chunk.parent_id or "",
                "doc_id": chunk.metadata.get("doc_id", ""),
                "source": chunk.metadata.get("source", ""),
                "page_num": chunk.metadata.get("page_num", 0),
                "created_at": chunk.metadata.get("created_at", int(time.time())),
            }
            data.append(row)

        # 分批插入
        batch_size = 500
        inserted = 0
        for i in range(0, len(data), batch_size):
            batch = data[i : i + batch_size]
            self.client.insert(collection_name=collection_name, data=batch)
            inserted += len(batch)

        logger.info(f"插入 {inserted} 条数据到 {collection_name}")
        return inserted

    def delete_chunks(self, kb_id: str, chunk_ids: list[str]) -> None:
        """根据 chunk ID 删除数据"""
        collection_name = self._collection_name(kb_id)
        if self.client.has_collection(collection_name):
            # 使用正确的 Milvus filter 语法
            id_list = ", ".join(f'"{cid}"' for cid in chunk_ids)
            self.client.delete(
                collection_name=collection_name,
                filter=f'id in [{id_list}]',
            )
            logger.info(f"从 {collection_name} 删除 {len(chunk_ids)} 条数据")

    def delete_by_doc_id(self, kb_id: str, doc_id: str) -> int:
        """根据文档 ID 删除所有相关 chunks"""
        collection_name = self._collection_name(kb_id)
        if not self.client.has_collection(collection_name):
            return 0

        # 先查询该文档的所有 chunk IDs
        results = self.client.query(
            collection_name=collection_name,
            filter=f'doc_id == "{doc_id}"',
            output_fields=["id"],
        )
        chunk_ids = [r["id"] for r in results]

        if chunk_ids:
            self.delete_chunks(kb_id, chunk_ids)

        return len(chunk_ids)

    def get_all_child_chunks(self, kb_id: str) -> list[Chunk]:
        """获取知识库中所有 child chunks"""
        collection_name = self._collection_name(kb_id)
        if not self.client.has_collection(collection_name):
            return []

        results = self.client.query(
            collection_name=collection_name,
            filter='chunk_type == "child"',
            output_fields=["id", "content", "kb_id", "doc_id", "parent_id", "chunk_type", "source", "page_num", "created_at"],
        )

        chunks = []
        for r in results:
            chunk = Chunk(
                chunk_id=r["id"],
                content=r["content"],
                chunk_type=ChunkType.CHILD,
                metadata={
                    "kb_id": r.get("kb_id", ""),
                    "doc_id": r.get("doc_id", ""),
                    "parent_id": r.get("parent_id", ""),
                    "source": r.get("source", ""),
                    "page_num": r.get("page_num", 0),
                    "created_at": r.get("created_at", 0),
                },
            )
            chunks.append(chunk)

        logger.debug(f"从 {collection_name} 获取 {len(chunks)} 个 child chunks")
        return chunks

    # -------------------- 检索 --------------------
    def search(
        self,
        kb_id: str,
        query_vector: list[float],
        top_k: int = 20,
        filter_expr: str = "",
        output_fields: Optional[list[str]] = None,
    ) -> list[dict]:
        """
        向量相似度检索

        Args:
            kb_id: 知识库 ID
            query_vector: 查询向量
            top_k: 返回数量
            filter_expr: 过滤表达式
            output_fields: 返回字段

        Returns:
            检索结果列表
        """
        collection_name = self._collection_name(kb_id)

        if not self.client.has_collection(collection_name):
            logger.warning(f"Collection 不存在: {collection_name}")
            return []

        if output_fields is None:
            output_fields = ["id", "content", "chunk_type", "parent_id", "doc_id", "source", "page_num"]

        search_params = {
            "metric_type": "COSINE",
            "params": {
                "ef": self._search_params.get("ef", 128),
                "nprobe": self._search_params.get("nprobe", 16),
            },
        }

        results = self.client.search(
            collection_name=collection_name,
            data=[query_vector],
            limit=top_k,
            output_fields=output_fields,
            search_params=search_params,
            filter=filter_expr if filter_expr else None,
        )

        # 标准化结果
        formatted = []
        if results and results[0]:
            for hit in results[0]:
                formatted.append({
                    "chunk_id": hit["entity"]["id"],
                    "score": hit["distance"],
                    "content": hit["entity"].get("content", ""),
                    "chunk_type": hit["entity"].get("chunk_type", ""),
                    "parent_id": hit["entity"].get("parent_id", ""),
                    "doc_id": hit["entity"].get("doc_id", ""),
                    "source": hit["entity"].get("source", ""),
                    "page_num": hit["entity"].get("page_num", 0),
                })

        return formatted

    def get_parent_chunks(self, kb_id: str, parent_ids: list[str]) -> list[dict]:
        """
        获取 parent chunks 的完整内容

        当检索到 child chunks 后，使用此方法获取其 parent 的完整上下文。
        """
        collection_name = self._collection_name(kb_id)

        if not self.client.has_collection(collection_name):
            return []

        # 使用正确的 Milvus filter 语法
        id_list = ", ".join(f'"{pid}"' for pid in parent_ids)
        results = self.client.query(
            collection_name=collection_name,
            filter=f'id in [{id_list}]',
            output_fields=["id", "content", "chunk_type", "doc_id", "source", "page_num"],
        )

        return [
            {
                "chunk_id": r["id"],
                "content": r["content"],
                "chunk_type": r["chunk_type"],
                "doc_id": r.get("doc_id", ""),
                "source": r.get("source", ""),
                "page_num": r.get("page_num", 0),
            }
            for r in results
        ]

    def get_collection_stats(self, kb_id: str) -> dict:
        """获取 Collection 统计信息"""
        collection_name = self._collection_name(kb_id)

        if not self.client.has_collection(collection_name):
            return {"exists": False}

        stats = self.client.get_collection_stats(collection_name)
        return {
            "exists": True,
            "row_count": stats.get("row_count", 0),
            "collection_name": collection_name,
        }

    # -------------------- 多知识库检索 --------------------
    def search_multi_kb(
        self,
        kb_ids: list[str],
        query_vector: list[float],
        top_k: int = 20,
        filter_expr: str = "",
    ) -> list[dict]:
        """
        跨知识库检索

        在多个知识库中分别检索，合并结果后按分数排序。
        """
        all_results = []

        for kb_id in kb_ids:
            results = self.search(
                kb_id=kb_id,
                query_vector=query_vector,
                top_k=top_k,
                filter_expr=filter_expr,
            )
            for r in results:
                r["kb_id"] = kb_id
            all_results.extend(results)

        # 按分数排序
        all_results.sort(key=lambda x: x["score"], reverse=True)
        return all_results[:top_k]

