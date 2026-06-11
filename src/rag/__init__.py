"""
RAG 模块

企业级 RAG（Retrieval-Augmented Generation）知识库模块

核心组件:
- config: 配置管理（YAML + 环境变量覆盖）
- document_processor: 文档处理（PDF → Markdown → 切分）
- embedding: Embedding 模型管理（本地 / OpenAI 兼容接口）
- vector_store: 向量存储（Milvus，企业级高并发）
- knowledge_base: 知识库生命周期管理
- permission: RBAC 权限控制
- retriever: 混合检索（向量 + BM25 + RRF + 重排序）
- api: 对外服务接口

快速使用:
    from src.rag import RAGService, get_rag_service

    service = get_rag_service()
    results = await service.retrieve(query="试验委托书需要哪些信息？", user_id="user_001")
"""

from src.rag.config import RAGConfig, get_rag_config
from src.rag.api.rag_service import RAGService, get_rag_service
from src.rag.knowledge_base.manager import KnowledgeBaseManager
from src.rag.retriever.hybrid_retriever import HybridRetriever
from src.rag.permission.rbac import RBACManager, Permission

__all__ = [
    "RAGConfig",
    "get_rag_config",
    "RAGService",
    "get_rag_service",
    "KnowledgeBaseManager",
    "HybridRetriever",
    "RBACManager",
    "Permission",
]
