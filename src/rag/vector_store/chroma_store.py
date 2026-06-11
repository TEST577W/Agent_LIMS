"""
ChromaDB 向量存储

轻量级本地向量数据库，无需启动独立服务，适合开发测试环境和资源受限场景。

特点：
- 纯 Python 实现，无外部依赖
- 支持持久化到本地文件
- API 简洁，易于使用
- 适合中小规模知识库
"""

import time
from typing import Optional, List, Dict

from loguru import logger

from src.rag.document_processor.chunker import Chunk, ChunkType


class ChromaStore:
    """ChromaDB 向量存储实现"""

    def __init__(self, config=None):
        self.config = config
        self._collection_prefix = self.config.get("vector_store.collection_prefix", "rag_")
        self._dimension = self.config.get("embedding.dimension", 1024)
        self._client = None
        
        from pathlib import Path
        persist_dir = self.config.get("vector_store.chromadb.persist_directory", "data/chroma")
        self._persist_directory = str(Path(persist_dir).resolve())
        
        import os
        os.makedirs(self._persist_directory, exist_ok=True)
        logger.info(f"ChromaDB 持久化目录: {self._persist_directory}")

    @property
    def client(self):
        """获取 Chroma 客户端（懒加载）"""
        if self._client is None:
            self._connect()
        return self._client

    def _connect(self) -> None:
        """连接到 ChromaDB"""
        try:
            import chromadb
            from chromadb.config import Settings
            
            self._client = chromadb.PersistentClient(
                path=self._persist_directory,
                settings=Settings(
                    anonymized_telemetry=False,
                    is_persistent=True,
                )
            )
            logger.info(f"ChromaDB 连接成功: {self._persist_directory}")
        except ImportError:
            raise ImportError("ChromaDB 未安装，请安装 chromadb 包")
        except Exception as e:
            logger.error(f"ChromaDB 连接失败: {e}")
            raise

    def _collection_name(self, kb_id: str) -> str:
        """根据知识库 ID 生成 Collection 名称"""
        return f"{self._collection_prefix}{kb_id}"

    def create_collection(self, kb_id: str) -> None:
        """为知识库创建 Collection"""
        collection_name = self._collection_name(kb_id)
        
        try:
            collection = self.client.get_or_create_collection(
                name=collection_name,
                metadata={"kb_id": kb_id}
            )
            if collection is not None:
                logger.info(f"Collection 创建/获取成功: {collection_name}")
            else:
                raise RuntimeError(f"Collection 创建失败: {collection_name}")
        except Exception as e:
            logger.error(f"创建 Collection 失败: {collection_name}, 错误: {e}")
            raise

    def drop_collection(self, kb_id: str) -> None:
        """删除知识库 Collection"""
        collection_name = self._collection_name(kb_id)
        try:
            self.client.delete_collection(collection_name)
            logger.info(f"Collection 已删除: {collection_name}")
        except ValueError:
            logger.warning(f"Collection 不存在: {collection_name}")

    def insert_chunks(
        self,
        kb_id: str,
        chunks: List[Chunk],
        embeddings: List[List[float]],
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
        
        try:
            collection = self.client.get_collection(collection_name)
        except ValueError:
            self.create_collection(kb_id)
            collection = self.client.get_collection(collection_name)

        ids = [chunk.chunk_id for chunk in chunks]
        metadatas = []
        
        for chunk in chunks:
            metadata = {
                "chunk_type": chunk.chunk_type.value,
                "parent_id": chunk.parent_id or "",
                "doc_id": chunk.metadata.get("doc_id", ""),
                "source": chunk.metadata.get("source", ""),
                "page_num": chunk.metadata.get("page_num", 0),
                "created_at": chunk.metadata.get("created_at", int(time.time())),
            }
            metadatas.append(metadata)

        documents = [chunk.content for chunk in chunks]

        collection.add(
            ids=ids,
            embeddings=embeddings,
            metadatas=metadatas,
            documents=documents,
        )

        logger.info(f"插入 {len(chunks)} 条数据到 {collection_name}")
        return len(chunks)

    def delete_chunks(self, kb_id: str, chunk_ids: List[str]) -> None:
        """根据 chunk ID 删除数据"""
        collection_name = self._collection_name(kb_id)
        try:
            collection = self.client.get_collection(collection_name)
            collection.delete(ids=chunk_ids)
            logger.info(f"从 {collection_name} 删除 {len(chunk_ids)} 条数据")
        except ValueError:
            logger.warning(f"Collection 不存在: {collection_name}")

    def delete_by_doc_id(self, kb_id: str, doc_id: str) -> int:
        """根据文档 ID 删除所有相关 chunks"""
        collection_name = self._collection_name(kb_id)
        try:
            collection = self.client.get_collection(collection_name)
        except ValueError:
            return 0

        results = collection.get(
            where={"doc_id": doc_id},
            include=[]
        )
        
        chunk_ids = results.get("ids", [])
        
        if chunk_ids:
            collection.delete(ids=chunk_ids)
        
        logger.info(f"从 {collection_name} 删除文档 {doc_id} 的 {len(chunk_ids)} 条数据")
        return len(chunk_ids)

    def get_all_child_chunks(self, kb_id: str) -> List[Chunk]:
        """获取知识库中所有 child chunks"""
        collection_name = self._collection_name(kb_id)
        try:
            collection = self.client.get_collection(collection_name)
        except ValueError:
            return []

        results = collection.get(
            where={"chunk_type": "child"},
            include=["documents", "metadatas"]
        )

        chunks = []
        ids = results.get("ids", [])
        documents = results.get("documents", [])
        metadatas = results.get("metadatas", [])

        for idx, chunk_id in enumerate(ids):
            content = documents[idx] if idx < len(documents) else ""
            metadata = metadatas[idx] if idx < len(metadatas) else {}
            
            chunk = Chunk(
                chunk_id=chunk_id,
                content=content,
                chunk_type=ChunkType.CHILD,
                metadata={
                    "kb_id": kb_id,
                    "doc_id": metadata.get("doc_id", ""),
                    "parent_id": metadata.get("parent_id", ""),
                    "source": metadata.get("source", ""),
                    "page_num": metadata.get("page_num", 0),
                    "created_at": metadata.get("created_at", 0),
                },
            )
            chunks.append(chunk)

        logger.debug(f"从 {collection_name} 获取 {len(chunks)} 个 child chunks")
        return chunks

    def search(
        self,
        kb_id: str,
        query_vector: List[float],
        top_k: int = 20,
        filter_expr: str = "",
        output_fields: Optional[List[str]] = None,
    ) -> List[Dict]:
        """
        向量相似度检索

        Args:
            kb_id: 知识库 ID
            query_vector: 查询向量
            top_k: 返回数量
            filter_expr: 过滤表达式（ChromaDB 使用 where 字典）
            output_fields: 返回字段

        Returns:
            检索结果列表
        """
        del output_fields
        
        collection_name = self._collection_name(kb_id)
        
        try:
            collection = self.client.get_collection(collection_name)
        except (ValueError, Exception):
            logger.warning(f"Collection 不存在: {collection_name}")
            return []

        where = None
        if filter_expr:
            try:
                import ast
                where = ast.literal_eval(filter_expr)
            except:
                pass

        results = collection.query(
            query_embeddings=[query_vector],
            n_results=top_k,
            where=where,
            include=["documents", "metadatas", "distances"]
        )

        formatted = []
        # 新版本 ChromaDB 返回格式: {"ids": [[...]], "documents": [[...]], ...}
        if results and "ids" in results and len(results["ids"]) > 0:
            ids = results["ids"][0]
            documents = results["documents"][0] if "documents" in results and len(results["documents"]) > 0 else []
            metadatas = results["metadatas"][0] if "metadatas" in results and len(results["metadatas"]) > 0 else []
            distances = results["distances"][0] if "distances" in results and len(results["distances"]) > 0 else []
            
            for idx, hit in enumerate(ids):
                metadata = metadatas[idx] if idx < len(metadatas) else {}
                formatted.append({
                    "chunk_id": hit,
                    "score": 1 - (distances[idx] if idx < len(distances) else 1),
                    "content": documents[idx] if idx < len(documents) else "",
                    "chunk_type": metadata.get("chunk_type", ""),
                    "parent_id": metadata.get("parent_id", ""),
                    "doc_id": metadata.get("doc_id", ""),
                    "source": metadata.get("source", ""),
                    "page_num": metadata.get("page_num", 0),
                })

        return formatted

    def get_parent_chunks(self, kb_id: str, parent_ids: List[str]) -> List[Dict]:
        """
        获取 parent chunks 的完整内容

        当检索到 child chunks 后，使用此方法获取其 parent 的完整上下文。
        """
        collection_name = self._collection_name(kb_id)

        try:
            collection = self.client.get_collection(collection_name)
        except ValueError:
            return []

        results = collection.get(
            ids=parent_ids,
            include=["documents", "metadatas"]
        )

        formatted = []
        ids = results.get("ids", [])
        documents = results.get("documents", [])
        metadatas = results.get("metadatas", [])

        for idx, chunk_id in enumerate(ids):
            metadata = metadatas[idx] if idx < len(metadatas) else {}
            formatted.append({
                "chunk_id": chunk_id,
                "content": documents[idx] if idx < len(documents) else "",
                "chunk_type": metadata.get("chunk_type", ""),
                "doc_id": metadata.get("doc_id", ""),
                "source": metadata.get("source", ""),
                "page_num": metadata.get("page_num", 0),
            })

        return formatted

    def get_collection_stats(self, kb_id: str) -> Dict:
        """获取 Collection 统计信息"""
        collection_name = self._collection_name(kb_id)

        try:
            collection = self.client.get_collection(collection_name)
            return {
                "exists": True,
                "row_count": collection.count(),
                "collection_name": collection_name,
            }
        except ValueError:
            return {"exists": False}

    def search_multi_kb(
        self,
        kb_ids: List[str],
        query_vector: List[float],
        top_k: int = 20,
        filter_expr: str = "",
    ) -> List[Dict]:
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

        all_results.sort(key=lambda x: x["score"], reverse=True)
        return all_results[:top_k]