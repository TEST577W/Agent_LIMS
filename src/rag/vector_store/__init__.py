"""
向量存储模块

支持多种后端：
- MilvusStore: Milvus 向量存储（企业级高并发）
- ChromaStore: ChromaDB 轻量级本地向量数据库
- InMemoryVectorStore: 进程内内存存储（降级兜底）
"""

from src.rag.vector_store.milvus_store import MilvusStore
from src.rag.vector_store.chroma_store import ChromaStore
from src.rag.vector_store.in_memory_store import InMemoryVectorStore


def create_vector_store(config=None):
    """
    根据配置选择向量存储实现。
    
    优先级：
    1. 根据配置中的 vector_store.backend 选择后端
    2. 如果指定的后端不可用（依赖未安装等），自动降级到 InMemoryVectorStore
    
    Args:
        config: RAG 配置对象
        
    Returns:
        向量存储实例
    """
    from loguru import logger
    
    if config is None:
        from src.rag.config import get_rag_config
        config = get_rag_config()
    
    backend = config.get("vector_store.backend", "milvus")
    
    try:
        if backend == "chromadb":
            logger.info("使用 ChromaDB 向量存储")
            return ChromaStore(config)
        elif backend == "in_memory":
            logger.info("使用内存向量存储")
            return InMemoryVectorStore(config)
        elif backend == "milvus" or backend == "zilliz_cloud":
            logger.info(f"使用 Milvus 向量存储 (backend={backend})")
            return MilvusStore(config)
        else:
            logger.warning(f"未知的向量存储后端: {backend}，使用内存存储兜底")
            return InMemoryVectorStore(config)
    except ImportError as e:
        logger.warning(f"指定的向量存储后端 {backend} 依赖未安装: {e}，使用内存存储兜底")
        return InMemoryVectorStore(config)
    except Exception as e:
        logger.error(f"初始化向量存储失败: {e}，使用内存存储兜底")
        return InMemoryVectorStore(config)


__all__ = ["MilvusStore", "ChromaStore", "InMemoryVectorStore", "create_vector_store"]