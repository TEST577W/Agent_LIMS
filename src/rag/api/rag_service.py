"""
RAG 对外服务接口

提供统一的 RAG 服务层，是 Agent 系统调用 RAG 模块的唯一入口。
所有对外暴露的功能都通过 RAGService 类提供。

设计原则：
1. 接口简洁：Agent 只需调用 retrieve() 即可获取上下文
2. 权限透明：内部自动处理权限过滤，调用方无需关心
3. 缓存加速：高频查询自动缓存
4. 异步优先：所有方法均支持异步调用
"""

import json
import time
from typing import Any, Optional

from loguru import logger

from src.rag.config import get_rag_config, RAGConfig
from src.rag.knowledge_base.manager import KnowledgeBaseManager
from src.rag.retriever.hybrid_retriever import HybridRetriever


class RAGService:
    """
    RAG 服务 - Agent 系统调用入口

    核心接口：
    - retrieve(): 检索知识库，返回相关上下文
    - add_document(): 添加文档到知识库
    - create_knowledge_base(): 创建知识库
    - delete_knowledge_base(): 删除知识库
    - preload(): 预加载所有组件（用于启动时优化）

    使用示例:
        service = RAGService()
        await service.preload()  # 预加载（可选，用于启动时）
        results = await service.retrieve(
            query="试验委托书需要哪些信息？",
            user_id="user_001",
        )
    """

    def __init__(self, config: Optional[RAGConfig] = None):
        self.config = config or get_rag_config()
        self._kb_manager = KnowledgeBaseManager(self.config)
        self._retriever = HybridRetriever(self._kb_manager, self.config)
        self._rbac = self._kb_manager.rbac
        self._cache = self._init_cache()

    async def preload(self) -> dict:
        """
        预加载所有组件，减少首次查询的响应时间
        
        预加载内容：
        1. 知识库元数据缓存
        2. Embedding 模型（如果是本地模式）
        3. Reranker 模型（如果启用且是本地模式）
        
        Returns:
            dict: 预加载结果，包含各组件的加载状态
        """
        import asyncio
        
        results = {
            "metadata_cache": False,
            "embedder": False,
            "reranker": False,
        }
        
        logger.info("开始 RAGService 预加载...")
        
        # 1. 预加载知识库元数据缓存
        try:
            logger.info("预加载知识库元数据缓存...")
            await self._kb_manager._ensure_metadata_loaded()
            results["metadata_cache"] = True
            logger.info("知识库元数据缓存预加载完成")
        except Exception as e:
            logger.warning(f"知识库元数据缓存预加载失败: {e}")
        
        # 2. 预加载 Embedding 模型
        try:
            logger.info("预加载 Embedding 模型...")
            embedder = self._kb_manager.embedder
            if embedder.mode == "local":
                await embedder.async_preload()
                results["embedder"] = embedder._model is not None
                logger.info(f"Embedding 模型预加载完成: {results['embedder']}")
            else:
                results["embedder"] = True
                logger.info("非本地 Embedding 模式，跳过预加载")
        except Exception as e:
            logger.warning(f"Embedding 模型预加载失败: {e}")
        
        # 3. 预加载 Reranker 模型
        try:
            logger.info("预加载 Reranker 模型...")
            reranker = self._retriever._reranker
            if reranker and hasattr(reranker, "preload"):
                await asyncio.to_thread(reranker.preload)
                # 检查 BGEReranker 是否有 _model 属性
                if hasattr(reranker, "_model"):
                    results["reranker"] = reranker._model is not None
                else:
                    results["reranker"] = True
                logger.info(f"Reranker 模型预加载完成: {results['reranker']}")
            else:
                results["reranker"] = True
                logger.info("Reranker 未启用或不支持预加载，跳过")
        except Exception as e:
            logger.warning(f"Reranker 模型预加载失败: {e}")
        
        all_success = all(results.values())
        logger.info(f"RAGService 预加载完成: {results}")
        
        return results

    def _init_cache(self):
        """初始化缓存"""
        if not self.config.get("cache.enabled", True):
            return None

        backend = self.config.get("cache.backend", "redis")
        if backend == "redis":
            try:
                import redis
                r = redis.Redis(
                    host=self.config.get("cache.redis.host", "localhost"),
                    port=self.config.get("cache.redis.port", 6379),
                    password=self.config.get("cache.redis.password", "") or None,
                    db=self.config.get("cache.redis.db", 0),
                    decode_responses=True,
                )
                r.ping()
                logger.info("Redis 缓存连接成功")
                return r
            except Exception as e:
                logger.warning(f"Redis 缓存连接失败，使用内存缓存: {e}")
                return MemoryCache()
        else:
            return MemoryCache()

    # ==================== 检索接口（核心） ====================

    async def retrieve(
        self,
        query: str,
        user_id: str = "",
        kb_ids: Optional[list[str]] = None,
        top_k: int = 5,
        enable_rerank: bool = True,
        expand_parent: bool = True,
    ) -> list[dict]:
        """
        检索知识库

        这是 Agent 调用 RAG 模块的主要接口。

        Args:
            query: 查询文本
            user_id: 用户 ID（用于权限控制）
            kb_ids: 指定知识库 ID 列表（为空则检索用户有权限的所有知识库）
            top_k: 返回结果数量
            enable_rerank: 是否启用重排序
            expand_parent: 是否扩展 Parent-Child 上下文

        Returns:
            检索结果列表，每个元素:
            {
                "content": str,          # 文本内容
                "score": float,          # 相关性分数
                "source": str,           # 来源文件
                "doc_id": str,           # 文档 ID
                "kb_id": str,            # 知识库 ID
                "chunk_type": str,       # chunk 类型
                "page_num": int,         # 页码
            }
        """
        # 缓存检查
        cache_key = self._make_cache_key(query, user_id, kb_ids, top_k, enable_rerank, expand_parent)
        cached = self._get_cache(cache_key)
        if cached is not None:
            logger.debug(f"缓存命中: {query[:30]}...")
            return cached

        # 确保元数据已加载（包括 RBAC ACL）
        await self._kb_manager._ensure_metadata_loaded()

        # 确定检索范围
        if kb_ids is None:
            # 检索用户有权限的所有知识库
            kb_ids = self._rbac.get_accessible_kb_ids(user_id)
            if not kb_ids:
                logger.warning(f"用户 {user_id} 无可访问的知识库")
                return []

        # 执行检索
        results = await self._retriever.retrieve(
            query=query,
            kb_ids=kb_ids,
            user_id=user_id,
            top_k=top_k,
            enable_rerank=enable_rerank,
            expand_parent=expand_parent,
        )

        # 缓存结果
        self._set_cache(cache_key, results)

        logger.info(f"检索完成: query='{query[:30]}...', user={user_id}, results={len(results)}")
        return results

    async def retrieve_for_agent(
        self,
        query: str,
        agent_id: str,
        kb_ids: Optional[list[str]] = None,
        top_k: int = 5,
    ) -> list[dict]:
        """
        Agent 专用检索接口

        与 retrieve() 类似，但使用 agent_id 代替 user_id，
        便于 Agent 作为独立实体访问知识库。

        Args:
            query: 查询文本
            agent_id: Agent ID
            kb_ids: 知识库 ID 列表
            top_k: 返回结果数量

        Returns:
            检索结果列表
        """
        # Agent 默认使用 viewer 角色
        if agent_id not in [u.user_id for u in self._rbac._users.values()]:
            self._rbac.register_user(agent_id, f"agent_{agent_id}", ["viewer"])

        return await self.retrieve(
            query=query,
            user_id=agent_id,
            kb_ids=kb_ids,
            top_k=top_k,
        )

    # ==================== 知识库管理接口 ====================

    async def create_knowledge_base(
        self,
        name: str,
        description: str = "",
        is_public: bool = False,
        allowed_roles: Optional[list[str]] = None,
        owner_user_id: str = "",
    ) -> dict:
        """
        创建知识库

        Returns:
            知识库信息字典
        """
        kb = await self._kb_manager.create_knowledge_base(
            name=name,
            description=description,
            is_public=is_public,
            allowed_roles=allowed_roles,
            owner_user_id=owner_user_id,
        )
        return {
            "kb_id": kb.kb_id,
            "name": kb.name,
            "description": kb.description,
            "status": kb.status.value,
            "is_public": kb.is_public,
        }

    async def delete_knowledge_base(self, kb_id: str, user_id: str = "") -> bool:
        """删除知识库"""
        return await self._kb_manager.delete_knowledge_base(kb_id, user_id)

    async def update_knowledge_base(
        self,
        kb_id: str,
        name: Optional[str] = None,
        description: Optional[str] = None,
        is_public: Optional[bool] = None,
    ) -> dict:
        """更新知识库"""
        kb = await self._kb_manager.update_knowledge_base(kb_id, name, description, is_public)
        return {
            "kb_id": kb.kb_id,
            "name": kb.name,
            "description": kb.description,
            "status": kb.status.value,
        }

    async def list_knowledge_bases(self, user_id: str = "") -> list[dict]:
        """列出知识库"""
        await self._kb_manager._ensure_metadata_loaded()
        kbs = self._kb_manager.list_knowledge_bases(user_id)
        return [
            {
                "kb_id": kb.kb_id,
                "name": kb.name,
                "description": kb.description,
                "status": kb.status.value,
                "doc_count": kb.doc_count,
                "chunk_count": kb.chunk_count,
                "is_public": kb.is_public,
                "created_at": kb.created_at,
            }
            for kb in kbs
        ]

    # ==================== 文档管理接口 ====================

    async def add_document(
        self,
        kb_id: str,
        file_path: str,
        user_id: str = "",
        metadata: Optional[dict] = None,
    ) -> dict:
        """
        添加文档到知识库

        完整流水线：PDF → Markdown → 切分 → Embedding → 入库

        Returns:
            文档信息字典
        """
        doc = await self._kb_manager.add_document(kb_id, file_path, user_id, metadata)
        return {
            "doc_id": doc.doc_id,
            "kb_id": doc.kb_id,
            "filename": doc.filename,
            "status": doc.status.value,
            "page_count": doc.page_count,
            "chunk_count": doc.chunk_count,
        }

    async def delete_document(self, kb_id: str, doc_id: str, user_id: str = "") -> bool:
        """删除文档"""
        return await self._kb_manager.delete_document(kb_id, doc_id, user_id)

    async def update_document(self, kb_id: str, doc_id: str, new_file_path: str, user_id: str = "") -> dict:
        """更新文档"""
        doc = await self._kb_manager.update_document(kb_id, doc_id, new_file_path, user_id)
        return {
            "doc_id": doc.doc_id,
            "kb_id": doc.kb_id,
            "filename": doc.filename,
            "status": doc.status.value,
        }

    async def list_documents(self, kb_id: str, user_id: str = "") -> list[dict]:
        """列出文档"""
        await self._kb_manager._ensure_metadata_loaded()
        docs = self._kb_manager.list_documents(kb_id, user_id)
        return [
            {
                "doc_id": doc.doc_id,
                "kb_id": doc.kb_id,
                "filename": doc.filename,
                "status": doc.status.value,
                "page_count": doc.page_count,
                "chunk_count": doc.chunk_count,
                "created_at": doc.created_at,
            }
            for doc in docs
        ]

    # ==================== 权限管理接口 ====================

    def register_user(self, user_id: str, username: str, roles: list[str]) -> dict:
        """注册用户"""
        user = self._rbac.register_user(user_id, username, roles)
        return {"user_id": user.user_id, "username": user.username, "roles": user.roles}

    def update_user_roles(self, user_id: str, roles: list[str]) -> dict:
        """更新用户角色"""
        user = self._rbac.update_user_roles(user_id, roles)
        return {"user_id": user.user_id, "username": user.username, "roles": user.roles}

    def set_kb_permission(
        self,
        kb_id: str,
        is_public: bool = False,
        allowed_roles: Optional[list[str]] = None,
        denied_roles: Optional[list[str]] = None,
        allowed_users: Optional[list[str]] = None,
        denied_users: Optional[list[str]] = None,
    ) -> dict:
        """设置知识库权限"""
        acl = self._rbac.set_kb_acl(kb_id, is_public, allowed_roles, denied_roles, allowed_users, denied_users)
        return {
            "kb_id": acl.kb_id,
            "is_public": acl.is_public,
            "allowed_roles": acl.allowed_roles,
            "denied_roles": acl.denied_roles,
        }

    # ==================== 记忆感知检索 ====================

    async def retrieve_with_memory(
        self,
        query: str,
        agent_id: str,
        user_id: str = "",
        session_id: str = "",
        kb_ids: Optional[list[str]] = None,
        top_k: int = 5,
    ) -> dict:
        """
        记忆感知检索（融合记忆与知识库）

        这是 Agent 系统使用记忆增强检索的入口。
        内部委托给 MemoryService 实现。

        Args:
            query: 查询文本
            agent_id: Agent ID
            user_id: 用户 ID
            session_id: 当前会话 ID
            kb_ids: 知识库 ID 列表
            top_k: 返回结果数量

        Returns:
            融合检索结果字典
        """
        from src.rag.memory.api.memory_service import get_memory_service
        memory_service = get_memory_service()
        return await memory_service.retrieve_with_memory(
            query=query,
            agent_id=agent_id,
            user_id=user_id,
            session_id=session_id,
            kb_ids=kb_ids,
            top_k=top_k,
        )

    # ==================== 缓存管理 ====================

    def _make_cache_key(self, query: str, user_id: str, kb_ids: Optional[list[str]], top_k: int, 
                          enable_rerank: bool = True, expand_parent: bool = True) -> str:
        """生成缓存键"""
        key_parts = [
            query, 
            user_id, 
            json.dumps(kb_ids or [], sort_keys=True), 
            str(top_k),
            str(enable_rerank),
            str(expand_parent)
        ]
        return "rag:" + ":".join(key_parts)

    def _get_cache(self, key: str) -> Optional[list[dict]]:
        """从缓存获取"""
        if not self._cache:
            return None
        try:
            cached = self._cache.get(key)
            if cached:
                return json.loads(cached) if isinstance(cached, str) else cached
        except Exception:
            pass
        return None

    def _set_cache(self, key: str, value: list[dict]) -> None:
        """写入缓存"""
        if not self._cache:
            return
        try:
            ttl = self.config.get("cache.ttl", 3600)
            if isinstance(self._cache, MemoryCache):
                self._cache.set(key, value, ttl)
            else:
                self._cache.setex(key, ttl, json.dumps(value, ensure_ascii=False))
        except Exception as e:
            logger.warning(f"缓存写入失败: {e}")

    def clear_cache(self) -> None:
        """清空缓存"""
        if self._cache:
            try:
                if isinstance(self._cache, MemoryCache):
                    self._cache.clear()
                else:
                    self._cache.flushdb()
                logger.info("缓存已清空")
            except Exception as e:
                logger.warning(f"缓存清空失败: {e}")

    async def close(self) -> None:
        """关闭服务，释放资源"""
        if self._cache:
            try:
                if isinstance(self._cache, MemoryCache):
                    self._cache.clear()
                else:
                    self._cache.close()
                    logger.info("Redis 缓存连接已关闭")
            except Exception as e:
                logger.warning(f"关闭缓存连接失败: {e}")
            self._cache = None


class MemoryCache:
    """内存缓存（Redis 不可用时的后备方案）"""

    def __init__(self):
        self._store: dict = {}

    def get(self, key: str):
        item = self._store.get(key)
        if item and item["expires_at"] > time.time():
            return item["value"]
        self._store.pop(key, None)
        return None

    def set(self, key: str, value: Any, ttl: int = 3600):
        self._store[key] = {"value": value, "expires_at": time.time() + ttl}

    def clear(self):
        self._store.clear()

    def setex(self, key: str, ttl: int, value: str):
        self.set(key, value, ttl)

    def flushdb(self):
        self.clear()


# ==================== 全局单例 ====================

_global_service: Optional[RAGService] = None


def get_rag_service() -> RAGService:
    """获取全局 RAG 服务实例"""
    global _global_service
    if _global_service is None:
        _global_service = RAGService()
    return _global_service
