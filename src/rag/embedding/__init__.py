"""
Embedding 模块

- Embedder: 统一 Embedding 接口（本地模型 / OpenAI 兼容接口）
"""

from src.rag.embedding.embedder import Embedder

__all__ = ["Embedder"]
