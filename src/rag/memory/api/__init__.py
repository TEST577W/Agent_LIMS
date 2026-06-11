"""
记忆管理服务接口

- MemoryService: 统一服务层（Agent 系统调用入口）
- get_memory_service: 获取全局服务实例
"""

from src.rag.memory.api.memory_service import MemoryService, get_memory_service

__all__ = ["MemoryService", "get_memory_service"]
