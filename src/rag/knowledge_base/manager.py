"""
知识库管理器

提供知识库的完整生命周期管理：
- 创建/删除知识库
- 添加/更新/删除文档
- 文档处理流水线（PDF → Markdown → 切分 → Embedding → 入库）
- 元数据管理（PostgreSQL）

支持快速、自由地更新知识库内容，是 RAG 模块的核心调度器。
"""

import time
import uuid
from typing import Any, Optional

from loguru import logger

from src.rag.config import get_rag_config
from src.rag.document_processor.pdf_converter import PDFConverter
from src.rag.document_processor.chunker import Chunker, Chunk, ChunkType
from src.rag.embedding.embedder import Embedder
from src.rag.knowledge_base.models import Document, DocumentStatus, KnowledgeBase, KnowledgeBaseStatus
from src.rag.vector_store import create_vector_store
from src.rag.permission.rbac import RBACManager, Permission
from src.rag.metadata_store.postgres_store import get_postgres_store


class KnowledgeBaseManager:
    """
    知识库管理器

    核心职责：
    1. 知识库 CRUD
    2. 文档处理流水线编排
    3. 元数据持久化
    4. 权限集成
    """

    def __init__(self, config=None):
        self.config = config or get_rag_config()
        self._converter = PDFConverter(self.config)
        self._chunker = Chunker(self.config)
        self._embedder = Embedder(self.config)
        self._metadata_store = get_postgres_store()
        self._vector_store = create_vector_store(self.config)
        self._rbac = RBACManager(self.config, metadata_store=self._metadata_store)
        self._metadata_loaded = False  # 懒加载标志

        # 内存缓存（加速访问，与 PostgreSQL 同步）
        self._knowledge_bases: dict[str, KnowledgeBase] = {}
        self._documents: dict[str, Document] = {}
        self._kb_documents: dict[str, list[str]] = {}  # kb_id → [doc_id, ...]

        # BM25 索引（每个知识库一个）
        self._bm25_indexes: dict[str, Any] = {}
        self._bm25_chunks: dict[str, list[Chunk]] = {}  # 用于 BM25 检索时回溯内容

        # 异步初始化：加载元数据缓存
        # 不再在同步 __init__ 中调用 asyncio.create_task，改为懒加载

    async def _ensure_metadata_loaded(self):
        """确保元数据已加载（懒加载，首次访问时触发）"""
        if not self._metadata_loaded:
            await self._load_metadata_cache()
            self._metadata_loaded = True

    async def _load_metadata_cache(self):
        """从 PostgreSQL 加载元数据到内存缓存"""
        try:
            # 加载知识库
            kbs = await self._metadata_store.list_knowledge_bases()
            for kb in kbs:
                self._knowledge_bases[kb.kb_id] = kb
                self._kb_documents[kb.kb_id] = []

            # 加载文档
            for kb_id in self._knowledge_bases:
                docs = await self._metadata_store.list_documents(kb_id)
                for doc in docs:
                    self._documents[doc.doc_id] = doc
                    self._kb_documents[kb_id].append(doc.doc_id)

            logger.info(f"元数据缓存加载完成: {len(self._knowledge_bases)} 个知识库, {len(self._documents)} 个文档")

            # 加载 RBAC 持久化数据
            await self._rbac.load_from_store()
        except Exception as e:
            logger.warning(f"元数据缓存加载失败（可能数据库未启动）: {e}")

    # ==================== 知识库管理 ====================

    async def create_knowledge_base(
        self,
        name: str,
        description: str = "",
        is_public: bool = False,
        allowed_roles: Optional[list[str]] = None,
        owner_user_id: Optional[str] = None,
    ) -> KnowledgeBase:
        """
        创建知识库

        Args:
            name: 知识库名称
            description: 描述
            is_public: 是否公开
            allowed_roles: 允许访问的角色
            owner_user_id: 所有者用户 ID

        Returns:
            创建的知识库
        """
        await self._ensure_metadata_loaded()
        kb_id = str(uuid.uuid4())
        now = int(time.time())

        kb = KnowledgeBase(
            kb_id=kb_id,
            name=name,
            description=description,
            status=KnowledgeBaseStatus.BUILDING,
            is_public=is_public,
            created_at=now,
            updated_at=now,
        )

        # 创建 Milvus Collection
        try:
            self._vector_store.create_collection(kb_id)
            kb.status = KnowledgeBaseStatus.ACTIVE
        except Exception as e:
            kb.status = KnowledgeBaseStatus.ERROR
            logger.error(f"创建知识库 Collection 失败: {e}")
            raise

        self._knowledge_bases[kb_id] = kb
        self._kb_documents[kb_id] = []

        # 持久化到 PostgreSQL
        try:
            await self._metadata_store.save_knowledge_base(kb)
        except Exception as e:
            self._knowledge_bases.pop(kb_id, None)
            self._kb_documents.pop(kb_id, None)
            try:
                self._vector_store.drop_collection(kb_id)
            except Exception as cleanup_error:
                logger.warning(f"知识库创建回滚失败: {cleanup_error}")
            logger.error(f"知识库元数据持久化失败，创建已回滚: {e}")
            raise

        # 设置权限
        self._rbac.set_kb_acl(
            kb_id=kb_id,
            is_public=is_public,
            allowed_roles=allowed_roles or (["admin", "editor", "viewer"] if not is_public else []),
            allowed_users=[owner_user_id] if owner_user_id else [],
        )

        logger.info(f"知识库创建成功: {name} ({kb_id})")
        return kb

    async def delete_knowledge_base(self, kb_id: str, user_id: str = "") -> bool:
        """
        删除知识库

        需要管理员权限。
        """
        await self._ensure_metadata_loaded()
        if not self._rbac.check_permission(user_id, Permission.KB_DELETE, kb_id):
            raise PermissionError(f"用户 {user_id} 无权删除知识库 {kb_id}")

        if kb_id not in self._knowledge_bases:
            raise ValueError(f"知识库不存在: {kb_id}")

        # 删除向量数据
        self._vector_store.drop_collection(kb_id)

        # 删除元数据（PostgreSQL）
        await self._metadata_store.delete_knowledge_base(kb_id)

        # 删除内存缓存
        del self._knowledge_bases[kb_id]
        doc_ids = self._kb_documents.pop(kb_id, [])
        for doc_id in doc_ids:
            self._documents.pop(doc_id, None)

        # 删除 BM25 索引
        self._bm25_indexes.pop(kb_id, None)
        self._bm25_chunks.pop(kb_id, None)

        # 删除权限
        self._rbac.remove_kb_acl(kb_id)

        logger.info(f"知识库已删除: {kb_id}")
        return True

    async def update_knowledge_base(
        self,
        kb_id: str,
        name: Optional[str] = None,
        description: Optional[str] = None,
        is_public: Optional[bool] = None,
    ) -> KnowledgeBase:
        """更新知识库元数据"""
        await self._ensure_metadata_loaded()
        kb = self._knowledge_bases.get(kb_id)
        if not kb:
            raise ValueError(f"知识库不存在: {kb_id}")

        if name is not None:
            kb.name = name
        if description is not None:
            kb.description = description
        if is_public is not None:
            kb.is_public = is_public
            acl = self._rbac.get_kb_acl(kb_id)
            acl.is_public = is_public

        kb.updated_at = int(time.time())

        # 持久化到 PostgreSQL
        await self._metadata_store.save_knowledge_base(kb)

        return kb

    def get_knowledge_base(self, kb_id: str) -> Optional[KnowledgeBase]:
        """获取知识库"""
        return self._knowledge_bases.get(kb_id)

    def list_knowledge_bases(self, user_id: str = "") -> list[KnowledgeBase]:
        """列出用户有权限访问的知识库"""
        if not user_id:
            return list(self._knowledge_bases.values())

        accessible_ids = self._rbac.filter_kb_ids_by_permission(
            user_id, list(self._knowledge_bases.keys())
        )
        return [self._knowledge_bases[kb_id] for kb_id in accessible_ids if kb_id in self._knowledge_bases]

    # ==================== 文档管理 ====================

    async def add_document(
        self,
        kb_id: str,
        file_path: str,
        user_id: str = "",
        metadata: Optional[dict] = None,
    ) -> Document:
        """
        添加文档到知识库

        完整流水线：
        1. PDF → Markdown
        2. Markdown → Chunks (Parent-Child)
        3. Chunks → Embeddings
        4. Embeddings → Milvus
        5. 更新 BM25 索引
        6. 保存元数据
        """
        await self._ensure_metadata_loaded()
        if not self._rbac.check_permission(user_id, Permission.DOC_CREATE, kb_id):
            raise PermissionError(f"用户 {user_id} 无权在知识库 {kb_id} 中添加文档")

        if kb_id not in self._knowledge_bases:
            raise ValueError(f"知识库不存在: {kb_id}")

        doc_id = str(uuid.uuid4())
        now = int(time.time())

        doc = Document(
            doc_id=doc_id,
            kb_id=kb_id,
            filename=file_path.split("/")[-1].split("\\")[-1],
            source_path=file_path,
            status=DocumentStatus.PROCESSING,
            created_at=now,
            updated_at=now,
            metadata=metadata or {},
        )

        try:
            # Step 1: PDF → Markdown
            logger.info(f"[Step 1/5] 转换 PDF → Markdown: {file_path}")
            conversion = await self._converter.convert(file_path)
            if not conversion.success:
                doc.status = DocumentStatus.FAILED
                self._documents[doc_id] = doc
                raise RuntimeError(f"PDF 转换失败: {conversion.error_message}")

            doc.markdown_path = conversion.metadata.get("output_path", "")
            doc.page_count = conversion.page_count

            # Step 2: Markdown → Chunks
            logger.info(f"[Step 2/5] 切分文档: {file_path}")
            chunk_metadata = {
                "doc_id": doc_id,
                "source": file_path,
                "created_at": now,
                **(metadata or {}),
            }
            chunks = self._chunker.chunk(conversion.markdown_text, chunk_metadata)
            if not chunks:
                doc.status = DocumentStatus.FAILED
                self._documents[doc_id] = doc
                raise RuntimeError("文档切分结果为空")

            doc.chunk_count = len(chunks)

            # Step 3: Chunks → Embeddings
            logger.info(f"[Step 3/5] 生成 Embedding ({len(chunks)} chunks)")
            texts = [c.content for c in chunks]
            embeddings = self._embedder.embed_texts(texts)

            # Step 4: 写入 Milvus
            logger.info("[Step 4/5] 写入向量数据库")
            self._vector_store.insert_chunks(kb_id, chunks, embeddings)

            # Step 5: 更新 BM25 索引
            logger.info("[Step 5/5] 更新 BM25 索引")
            self._update_bm25_index(kb_id, chunks)

            # 更新元数据
            doc.status = DocumentStatus.COMPLETED
            kb = self._knowledge_bases[kb_id]
            kb.doc_count += 1
            kb.chunk_count += len(chunks)
            kb.updated_at = now

            logger.info(f"文档添加成功: {doc.filename} → {kb_id} ({len(chunks)} chunks)")

        except Exception as e:
            doc.status = DocumentStatus.FAILED
            logger.error(f"文档处理失败: {file_path}, 错误: {e}")
            raise

        finally:
            self._documents[doc_id] = doc
            if kb_id not in self._kb_documents:
                self._kb_documents[kb_id] = []
            self._kb_documents[kb_id].append(doc_id)

            # 持久化到 PostgreSQL
            try:
                await self._metadata_store.save_document(doc)
            except Exception as e:
                logger.warning(f"文档元数据持久化失败，已保留内存状态: {e}")
            # 同步知识库统计
            kb = self._knowledge_bases.get(kb_id)
            if kb:
                try:
                    await self._metadata_store.save_knowledge_base(kb)
                except Exception as e:
                    logger.warning(f"知识库统计持久化失败，已保留内存状态: {e}")

        return doc

    async def delete_document(self, kb_id: str, doc_id: str, user_id: str = "") -> bool:
        """从知识库删除文档"""
        await self._ensure_metadata_loaded()
        if not self._rbac.check_permission(user_id, Permission.DOC_DELETE, kb_id):
            raise PermissionError(f"用户 {user_id} 无权删除知识库 {kb_id} 中的文档")

        doc = self._documents.get(doc_id)
        if not doc:
            raise ValueError(f"文档不存在: {doc_id}")

        # 删除向量数据
        deleted_count = self._vector_store.delete_by_doc_id(kb_id, doc_id)

        # 删除 PostgreSQL 元数据
        await self._metadata_store.delete_document(doc_id)

        # 删除内存缓存
        del self._documents[doc_id]
        if kb_id in self._kb_documents:
            self._kb_documents[kb_id] = [d for d in self._kb_documents[kb_id] if d != doc_id]

        # 更新知识库统计
        kb = self._knowledge_bases.get(kb_id)
        if kb:
            kb.doc_count = max(0, kb.doc_count - 1)
            kb.chunk_count = max(0, kb.chunk_count - deleted_count)
            kb.updated_at = int(time.time())
            await self._metadata_store.save_knowledge_base(kb)

        # 重建 BM25 索引
        self._rebuild_bm25_index(kb_id)

        logger.info(f"文档已删除: {doc_id} from {kb_id}")
        return True

    async def update_document(self, kb_id: str, doc_id: str, new_file_path: str, user_id: str = "") -> Document:
        """
        更新文档（删除旧版本，添加新版本）

        实现知识库的自由更新。
        """
        # 先删除旧文档
        await self.delete_document(kb_id, doc_id, user_id)

        # 添加新文档（复用 doc_id）
        new_doc = await self.add_document(kb_id, new_file_path, user_id)

        logger.info(f"文档更新成功: {doc_id} → {new_doc.doc_id}")
        return new_doc

    def get_document(self, doc_id: str) -> Optional[Document]:
        """获取文档"""
        return self._documents.get(doc_id)

    def list_documents(self, kb_id: str, user_id: str = "") -> list[Document]:
        """列出知识库中的文档"""
        if not self._rbac.check_permission(user_id, Permission.DOC_READ, kb_id):
            raise PermissionError(f"用户 {user_id} 无权访问知识库 {kb_id} 的文档")

        doc_ids = self._kb_documents.get(kb_id, [])
        return [self._documents[did] for did in doc_ids if did in self._documents]

    # ==================== BM25 索引管理 ====================

    def _update_bm25_index(self, kb_id: str, new_chunks: list[Chunk]) -> None:
        """增量更新 BM25 索引"""
        import jieba
        from rank_bm25 import BM25Okapi

        # 只索引 child chunks（更精准）
        child_chunks = [c for c in new_chunks if c.chunk_type == ChunkType.CHILD]
        if not child_chunks:
            child_chunks = new_chunks  # 如果没有 child，索引所有

        # 合并已有 chunks
        existing = self._bm25_chunks.get(kb_id, [])
        all_chunks = existing + child_chunks

        # 分词
        tokenized_corpus = []
        for chunk in all_chunks:
            tokens = list(jieba.cut(chunk.content))
            tokenized_corpus.append(tokens)

        # 构建索引
        if tokenized_corpus:
            self._bm25_indexes[kb_id] = BM25Okapi(tokenized_corpus)
            self._bm25_chunks[kb_id] = all_chunks

    def _rebuild_bm25_index(self, kb_id: str) -> None:
        """重建知识库的 BM25 索引"""
        # 从 Milvus 获取所有 child chunks 重建
        try:
            child_chunks = self._vector_store.get_all_child_chunks(kb_id)
            if child_chunks:
                # 使用 update_bm25_index 重新构建索引（会清空旧索引并添加新 chunks）
                self._bm25_indexes.pop(kb_id, None)
                self._bm25_chunks.pop(kb_id, None)
                self._update_bm25_index(kb_id, child_chunks)
                logger.info(f"BM25 索引重建完成: {kb_id} ({len(child_chunks)} chunks)")
            else:
                self._bm25_indexes.pop(kb_id, None)
                self._bm25_chunks.pop(kb_id, None)
                logger.info(f"BM25 索引已清空: {kb_id}（知识库中无 child chunks）")
        except Exception as e:
            logger.error(f"BM25 索引重建失败: {kb_id}, 错误: {e}")
            # 清空索引，下次查询时会重新构建
            self._bm25_indexes.pop(kb_id, None)
            self._bm25_chunks.pop(kb_id, None)

    def get_bm25_index(self, kb_id: str):
        """获取知识库的 BM25 索引"""
        return self._bm25_indexes.get(kb_id)

    def get_bm25_chunks(self, kb_id: str) -> list[Chunk]:
        """获取知识库的 BM25 chunks"""
        return self._bm25_chunks.get(kb_id, [])

    # ==================== 属性访问 ====================

    @property
    def rbac(self) -> RBACManager:
        """获取 RBAC 管理器"""
        return self._rbac

    @property
    def vector_store(self):
        """获取向量存储"""
        return self._vector_store

    @property
    def embedder(self) -> Embedder:
        """获取 Embedder"""
        return self._embedder

    @property
    def chunker(self) -> Chunker:
        """获取切分器"""
        return self._chunker

    @property
    def converter(self) -> PDFConverter:
        """获取 PDF 转换器"""
        return self._converter

