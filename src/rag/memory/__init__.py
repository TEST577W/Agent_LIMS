"""
Agent 记忆管理模块

支持三类记忆：情景记忆、语义记忆、程序记忆
支持双层隔离：Agent全局记忆 + 用户专属记忆

快速使用:
    from src.rag.memory import MemoryConfig, get_memory_config
    from src.rag.memory import MemoryEntry, MemoryType, MemoryScope

    config = get_memory_config()
    entry = MemoryEntry(content="用户偏好中文回复", memory_type=MemoryType.SEMANTIC)
"""

from src.rag.memory.models import (
    MemoryType,
    MemoryScope,
    MemoryStatus,
    SessionStatus,
    MemoryEntry,
    SessionContext,
    MemorySearchResult,
)
from src.rag.memory.config import MemoryConfig, get_memory_config

__all__ = [
    # 数据模型
    "MemoryType",
    "MemoryScope",
    "MemoryStatus",
    "SessionStatus",
    "MemoryEntry",
    "SessionContext",
    "MemorySearchResult",
    # 配置
    "MemoryConfig",
    "get_memory_config",
]
