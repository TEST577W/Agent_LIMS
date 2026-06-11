"""
RAG 对外服务接口

- RAGService: 统一服务层（Agent 系统调用入口）
- get_rag_service: 获取全局服务实例
"""

from src.rag.api.rag_service import RAGService, get_rag_service

__all__ = ["RAGService", "get_rag_service"]
