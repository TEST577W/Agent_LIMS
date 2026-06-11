"""
记忆管理服务 - Agent系统调用入口

提供统一的记忆管理服务层，是Agent系统调用记忆模块的唯一入口。

核心接口：
- retrieve_with_memory(): 记忆感知检索（融合RAG）
- create_session() / add_message() / close_session(): 会话管理
- get_memories() / add_memory() / delete_memory(): 长期记忆管理
- trigger_consolidation(): 触发记忆整合
- get_memory_stats(): 获取统计信息
"""

from typing import List, Optional

from loguru import logger

from src.rag.memory.config import MemoryConfig, get_memory_config
from src.rag.memory.models import MemoryEntry, MemoryScope, MemoryType


class MemoryService:
    """
    记忆管理服务 - Agent 系统调用入口

    使用示例:
        service = MemoryService()
        result = await service.retrieve_with_memory(
            query="试验委托流程",
            agent_id="agent_001",
            user_id="user_001",
        )
    """

    def __init__(self, config: Optional[MemoryConfig] = None):
        self.config = config or get_memory_config()
        # 懒加载各组件
        self._session_manager = None
        self._memory_store = None
        self._memory_encoder = None
        self._lifecycle_manager = None
        self._memory_retriever = None

    # ==================== 懒加载属性 ====================

    @property
    def session_manager(self):
        """懒加载 SessionManager"""
        if self._session_manager is None:
            from src.rag.memory.short_term.session_manager import SessionManager
            self._session_manager = SessionManager(self.config)
        return self._session_manager

    @property
    def memory_store(self):
        """懒加载 LongTermMemoryStore"""
        if self._memory_store is None:
            from src.rag.memory.long_term.memory_store import LongTermMemoryStore
            self._memory_store = LongTermMemoryStore(self.config)
        return self._memory_store

    @property
    def memory_encoder(self):
        """懒加载 MemoryEncoder"""
        if self._memory_encoder is None:
            from src.rag.memory.long_term.memory_encoder import MemoryEncoder
            self._memory_encoder = MemoryEncoder(self.config)
        return self._memory_encoder

    @property
    def lifecycle_manager(self):
        """懒加载 MemoryLifecycleManager"""
        if self._lifecycle_manager is None:
            from src.rag.memory.long_term.memory_lifecycle import MemoryLifecycleManager
            self._lifecycle_manager = MemoryLifecycleManager(self.config)
        return self._lifecycle_manager

    @property
    def memory_retriever(self):
        """懒加载 MemoryAwareRetriever"""
        if self._memory_retriever is None:
            from src.rag.memory.retriever.memory_retriever import MemoryAwareRetriever
            self._memory_retriever = MemoryAwareRetriever(self.config)
        return self._memory_retriever

    # ==================== 记忆感知检索 ====================

    async def retrieve_with_memory(
        self,
        query: str,
        agent_id: str,
        user_id: str = "",
        session_id: str = "",
        kb_ids: Optional[List[str]] = None,
        top_k: int = 5,
    ) -> dict:
        """
        记忆感知检索 - 融合短期/长期记忆与RAG知识库

        这是 Agent 系统使用记忆增强检索的核心入口。

        Args:
            query: 查询文本
            agent_id: Agent ID
            user_id: 用户 ID
            session_id: 当前会话 ID（用于获取短期记忆上下文）
            kb_ids: 知识库 ID 列表
            top_k: 返回结果数量

        Returns:
            {
                "results": [...],
                "short_term_context": {...},
                "metadata": {...},
            }
        """
        logger.info(
            f"记忆感知检索: query='{query[:50]}...', agent={agent_id}, "
            f"user={user_id}, session={session_id}"
        )

        result = await self.memory_retriever.retrieve(
            query=query,
            agent_id=agent_id,
            user_id=user_id,
            session_id=session_id,
            kb_ids=kb_ids,
            top_k=top_k,
        )
        return result

    # ==================== 会话管理 ====================

    async def create_session(self, agent_id: str, user_id: str) -> dict:
        """
        创建会话

        Args:
            agent_id: Agent ID
            user_id: 用户 ID

        Returns:
            包含 session_id 等信息的字典
        """
        session = await self.session_manager.create_session(
            agent_id=agent_id,
            user_id=user_id,
        )
        return {
            "session_id": session.session_id,
            "agent_id": session.agent_id,
            "user_id": session.user_id,
            "status": session.status.value,
            "created_at": session.created_at,
        }

    async def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: Optional[dict] = None,
    ) -> dict:
        """
        添加消息到会话

        Args:
            session_id: 会话 ID
            role: 角色 (user/assistant/system)
            content: 消息内容
            metadata: 附加元数据

        Returns:
            更新后的会话信息
        """
        session = await self.session_manager.add_message(
            session_id=session_id,
            role=role,
            content=content,
            metadata=metadata,
        )
        return {
            "session_id": session.session_id,
            "message_count": len(session.messages),
            "token_count": session.token_count,
            "status": session.status.value,
        }

    async def close_session(self, session_id: str) -> dict:
        """
        关闭会话，触发长期记忆提取

        流程：
        1. 获取会话
        2. 调用 MemoryLifecycleManager.promote_from_session() 提取长期记忆
        3. 关闭会话

        Args:
            session_id: 会话 ID

        Returns:
            关闭结果及提取的记忆信息
        """
        # 1. 获取会话
        session = await self.session_manager.get_session(session_id)
        if session is None:
            raise ValueError(f"会话不存在: {session_id}")

        # 2. 提取长期记忆
        promoted_ids: List[str] = []
        try:
            promoted_ids = await self.lifecycle_manager.promote_from_session(
                session=session,
                agent_id=session.agent_id,
            )
            logger.info(
                f"会话 {session_id} 关闭时提取 {len(promoted_ids)} 条长期记忆"
            )
        except Exception as e:
            logger.error(f"会话关闭时提取长期记忆失败: {e}")

        # 3. 关闭会话
        closed_session = await self.session_manager.close_session(session_id)

        return {
            "session_id": closed_session.session_id,
            "status": closed_session.status.value,
            "message_count": len(closed_session.messages),
            "promoted_memory_ids": promoted_ids,
        }

    # ==================== 长期记忆管理 ====================

    async def get_memories(
        self,
        agent_id: str,
        user_id: str = "",
        memory_type: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict:
        """
        查询长期记忆列表

        Args:
            agent_id: Agent ID
            user_id: 用户 ID（为空则不按用户过滤）
            memory_type: 记忆类型过滤 (episodic/semantic/procedural)
            limit: 返回数量上限
            offset: 偏移量

        Returns:
            {"memories": [...], "total": int}
        """
        # 将字符串类型转为枚举
        type_enum = None
        if memory_type:
            try:
                type_enum = MemoryType(memory_type)
            except ValueError:
                logger.warning(f"未知的记忆类型: {memory_type}")

        entries = await self.memory_store.list_memories(
            agent_id=agent_id,
            user_id=user_id if user_id else "",
            memory_type=type_enum,
            limit=limit,
            offset=offset,
        )

        memories = [self._entry_to_dict(e) for e in entries]
        return {
            "memories": memories,
            "total": len(memories),
        }

    async def add_memory(
        self,
        agent_id: str,
        user_id: str = "",
        content: str = "",
        memory_type: str = "semantic",
        scope: str = "user_specific",
        importance_score: float = 0.5,
        tags: Optional[List[str]] = None,
        metadata: Optional[dict] = None,
    ) -> dict:
        """
        手动添加一条长期记忆

        流程：生成 embedding → 保存到 store

        Args:
            agent_id: Agent ID
            user_id: 用户 ID
            content: 记忆内容
            memory_type: 记忆类型 (episodic/semantic/procedural)
            scope: 作用域 (agent_global/user_specific)
            importance_score: 重要性分数 (0-1)
            tags: 标签列表
            metadata: 附加元数据

        Returns:
            保存的记忆信息
        """
        # 解析枚举
        try:
            mem_type = MemoryType(memory_type)
        except ValueError:
            mem_type = MemoryType.SEMANTIC
            logger.warning(f"未知记忆类型 '{memory_type}'，使用默认 semantic")

        try:
            mem_scope = MemoryScope(scope)
        except ValueError:
            mem_scope = MemoryScope.USER_SPECIFIC
            logger.warning(f"未知作用域 '{scope}'，使用默认 user_specific")

        # 生成 embedding
        embedding: List[float] = []
        try:
            embedding = await self.memory_encoder.generate_embedding(content)
        except Exception as e:
            logger.warning(f"生成embedding失败（不影响保存）: {e}")

        # 构建记忆条目
        entry = MemoryEntry(
            memory_type=mem_type,
            scope=mem_scope,
            content=content,
            embedding=embedding,
            agent_id=agent_id,
            user_id=user_id if mem_scope == MemoryScope.USER_SPECIFIC else "",
            importance_score=importance_score,
            tags=tags or [],
            metadata=metadata or {},
        )

        # 保存
        memory_id = await self.memory_store.save_memory(entry)
        logger.info(f"手动添加长期记忆: {memory_id} (type={mem_type.value})")

        return {
            "memory_id": memory_id,
            "memory_type": mem_type.value,
            "scope": mem_scope.value,
            "content": content,
            "importance_score": importance_score,
        }

    async def delete_memory(self, memory_id: str) -> dict:
        """
        删除记忆

        Args:
            memory_id: 记忆 ID

        Returns:
            {"deleted": True/False}
        """
        try:
            await self.memory_store.delete_memory(memory_id)
            logger.info(f"记忆已删除: {memory_id}")
            return {"deleted": True, "memory_id": memory_id}
        except Exception as e:
            logger.error(f"删除记忆失败: {memory_id}, error={e}")
            return {"deleted": False, "memory_id": memory_id, "error": str(e)}

    # ==================== 生命周期管理 ====================

    async def trigger_consolidation(self, agent_id: str, user_id: str = "") -> dict:
        """
        手动触发记忆整合

        Args:
            agent_id: Agent ID
            user_id: 用户 ID

        Returns:
            整合结果统计
        """
        logger.info(f"手动触发记忆整合: agent={agent_id}, user={user_id}")
        result = await self.lifecycle_manager.consolidate(
            agent_id=agent_id,
            user_id=user_id if user_id else "",
        )
        return result

    async def trigger_forgetting(self, agent_id: str, user_id: str = "") -> dict:
        """
        手动触发遗忘

        Args:
            agent_id: Agent ID
            user_id: 用户 ID

        Returns:
            遗忘结果统计
        """
        logger.info(f"手动触发遗忘: agent={agent_id}, user={user_id}")
        result = await self.lifecycle_manager.forget(
            agent_id=agent_id,
            user_id=user_id if user_id else "",
        )
        return result

    async def get_memory_stats(self, agent_id: str, user_id: str = "") -> dict:
        """
        获取记忆统计信息

        Args:
            agent_id: Agent ID
            user_id: 用户 ID

        Returns:
            生命周期统计信息
        """
        return await self.lifecycle_manager.get_lifecycle_stats(
            agent_id=agent_id,
            user_id=user_id if user_id else "",
        )

    # ==================== 辅助方法 ====================

    @staticmethod
    def _entry_to_dict(entry: MemoryEntry) -> dict:
        """将 MemoryEntry 转为前端友好的字典"""
        return {
            "memory_id": entry.memory_id,
            "memory_type": entry.memory_type.value,
            "scope": entry.scope.value,
            "content": entry.content,
            "agent_id": entry.agent_id,
            "user_id": entry.user_id,
            "importance_score": entry.importance_score,
            "access_count": entry.access_count,
            "tags": entry.tags,
            "status": entry.status.value,
            "created_at": entry.created_at,
            "updated_at": entry.updated_at,
            "last_accessed_at": entry.last_accessed_at,
        }


# ==================== 全局单例 ====================

_global_memory_service: Optional[MemoryService] = None


def get_memory_service() -> MemoryService:
    """获取全局记忆服务实例"""
    global _global_memory_service
    if _global_memory_service is None:
        _global_memory_service = MemoryService()
    return _global_memory_service

