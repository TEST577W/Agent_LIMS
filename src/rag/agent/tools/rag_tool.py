"""
RAG检索工具 - 将RAG服务封装为工具

允许Agent通过工具调用的方式检索知识库。
"""

from typing import List, Optional

from loguru import logger

from src.rag.agent.tools.base import BaseTool
from src.rag.api.rag_service import get_rag_service


def ensure_user(user_id: str) -> str:
    """确保用户存在并拥有编辑权限"""
    rag_service = get_rag_service()
    normalized = (user_id or "").strip()
    
    # 支持常见的默认用户标识符
    if normalized in ("", "user", "default_user", "anonymous", "guest"):
        normalized = "local_user"
    
    # 确保用户已注册
    try:
        rag_service.register_user(normalized, normalized, ["editor"])
    except ValueError:
        # 用户已存在，更新角色
        try:
            rag_service.update_user_roles(normalized, ["editor"])
        except ValueError:
            pass
    
    return normalized


class RAGSearchTool(BaseTool):
    """
    RAG检索工具
    
    用于从知识库中检索相关文档片段。
    """
    
    name = "rag_search"
    description = "从知识库中检索与查询相关的文档片段。当需要回答用户的问题时，如果问题涉及特定领域知识或需要查找文档信息，请使用此工具。"
    category = "knowledge"
    
    async def _run(
        self,
        query: str,
        user_id: str = "",
        kb_ids: Optional[List[str]] = None,
        top_k: int = 5,
        enable_rerank: bool = True,
    ) -> List[dict]:
        """
        执行RAG检索
        
        Args:
            query: 查询文本
            user_id: 用户ID（用于权限控制）
            kb_ids: 指定知识库ID列表（为空则检索用户有权限的所有知识库）
            top_k: 返回结果数量
            enable_rerank: 是否启用重排序
        
        Returns:
            检索结果列表
        """
        logger.info(f"RAG检索工具调用: query='{query[:50]}...', user={user_id}")
        
        rag_service = get_rag_service()
        
        # 确保用户存在并拥有编辑权限
        resolved_user_id = ensure_user(user_id)
        
        results = await rag_service.retrieve(
            query=query,
            user_id=resolved_user_id,
            kb_ids=kb_ids,
            top_k=top_k,
            enable_rerank=enable_rerank,
        )
        
        logger.info(f"RAG检索完成: {len(results)} 条结果")
        return results


class RAGSearchWithMemoryTool(BaseTool):
    """
    记忆感知RAG检索工具
    
    融合短期/长期记忆与RAG知识库进行检索。
    """
    
    name = "rag_search_with_memory"
    description = "融合用户记忆与知识库进行检索。当需要回答用户的问题且需要考虑对话历史上下文时，请使用此工具。"
    category = "knowledge"
    
    async def _run(
        self,
        query: str,
        agent_id: str,
        user_id: str = "",
        session_id: str = "",
        kb_ids: Optional[List[str]] = None,
        top_k: int = 5,
    ) -> dict:
        """
        执行记忆感知RAG检索
        
        Args:
            query: 查询文本
            agent_id: Agent ID
            user_id: 用户ID
            session_id: 当前会话ID
            kb_ids: 指定知识库ID列表
            top_k: 返回结果数量
        
        Returns:
            融合检索结果字典
        """
        logger.info(f"记忆感知RAG检索: query='{query[:50]}...', agent={agent_id}, user={user_id}")
        
        rag_service = get_rag_service()
        
        # 确保用户存在并拥有编辑权限
        resolved_user_id = ensure_user(user_id)
        
        result = await rag_service.retrieve_with_memory(
            query=query,
            agent_id=agent_id,
            user_id=resolved_user_id,
            session_id=session_id,
            kb_ids=kb_ids,
            top_k=top_k,
        )
        
        return result


class KnowledgeBaseListTool(BaseTool):
    """
    知识库列表工具
    
    获取用户有权限访问的知识库列表。
    """
    
    name = "list_knowledge_bases"
    description = "获取用户有权限访问的知识库列表。当需要了解有哪些知识库可用时使用此工具。"
    category = "knowledge"
    
    async def _run(self, user_id: str = "") -> List[dict]:
        """
        获取知识库列表
        
        Args:
            user_id: 用户ID
        
        Returns:
            知识库列表
        """
        logger.info(f"获取知识库列表: user={user_id}")
        
        rag_service = get_rag_service()
        resolved_user_id = ensure_user(user_id)
        kbs = await rag_service.list_knowledge_bases(resolved_user_id)
        
        return kbs


# 自动注册工具
from src.rag.agent.tools.base import get_tool_registry
registry = get_tool_registry()
registry.register(RAGSearchTool())
registry.register(RAGSearchWithMemoryTool())
registry.register(KnowledgeBaseListTool())
